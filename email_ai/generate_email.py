#!/usr/bin/env python3

import argparse
import json
import os
import sys
from dataclasses import dataclass
from typing import Optional, Dict

try:
	from dotenv import load_dotenv  # type: ignore
	load_dotenv()
except Exception:
	pass

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

try:
	# openai>=1.0 interface
	from openai import OpenAI  # type: ignore
	_openai_available = True
except Exception:
	_openai_available = False


@dataclass
class EmailSpec:
	purpose: str
	audience: Optional[str]
	tone: Optional[str]
	cta: Optional[str]
	brand: Optional[str]
	word_count: Optional[int]


def generate_offline(spec: EmailSpec) -> Dict[str, str]:
	"""Deterministic, dependency-free fallback generator.
	This uses simple heuristics and templates to create a decent email.
	"""
	tone_phrase = {
		"friendly": ["We're thrilled", "We can't wait", "We're excited"],
		"professional": ["We are pleased", "We would like", "We are delighted"],
		"casual": ["Hey there", "Quick note", "Just dropping in"],
	}.get((spec.tone or "").lower(), ["We are pleased", "We are excited"])

	greeting = "Hi" if (spec.tone or "").lower() == "casual" else "Hello"
	brand = spec.brand or "Our Team"
	cta_text = spec.cta or "Get Started"

	subject = f"{spec.purpose}"
	if spec.audience:
		subject = f"{subject} for {spec.audience.title()}"

	opening = f"{greeting}{',' if (spec.tone or '').lower()=='casual' else ','}"
	lead = f"{tone_phrase[0]} to share an update about {spec.purpose.lower()}."
	value = "Here is what you can expect:"
	bullets = [
		f"A smoother experience tailored for {spec.audience}" if spec.audience else "A smoother experience tailored for you",
		"Clear next steps to help you succeed",
		f"Resources and support from {brand}",
	]

	body_lines = [
		opening,
		"",
		lead,
		value,
		"",
		* [f"- {item}" for item in bullets],
		"",
		f"When you're ready, click below to {cta_text.lower()}.",
		"",
		f"— {brand}",
	]

	word_limit = spec.word_count or 180
	body_text = "\n".join(body_lines)
	if len(body_text.split()) > word_limit:
		# naive trim by sentences
		sentences = body_text.split("\n")
		trimmed = []
		count = 0
		for s in sentences:
			wc = len(s.split())
			if count + wc > word_limit:
				break
			trimmed.append(s)
			count += wc
		body_text = "\n".join(trimmed)

	html_parts = ["<div>"]
	# paragraphs
	html_parts.append(f"<p>{opening}</p>")
	html_parts.append(f"<p>{lead}</p>")
	html_parts.append(f"<p>{value}</p>")
	# bullets
	html_parts.append("<ul>")
	for item in bullets:
		html_parts.append(f"<li>{item}</li>")
	html_parts.append("</ul>")
	# cta and signoff
	html_parts.append(f"<p>When you're ready, click below to {cta_text.lower()}.</p>")
	html_parts.append(f"<p>— {brand}</p>")
	html_parts.append("</div>")
	body_html = "".join(html_parts)

	return {"subject": subject, "body_html": body_html}


def generate_with_openai(spec: EmailSpec) -> Dict[str, str]:
	if not (_openai_available and OPENAI_API_KEY):
		return generate_offline(spec)

	client = OpenAI(api_key=OPENAI_API_KEY)
	system = (
		"You write well-structured, accessible, high-conversion marketing and product emails. "
		"Return concise HTML body (no external CSS) and a compelling subject line. Avoid spammy words."
	)
	user = {
		"purpose": spec.purpose,
		"audience": spec.audience,
		"tone": spec.tone,
		"cta": spec.cta,
		"brand": spec.brand,
		"word_count": spec.word_count,
	}

	prompt = (
		"Generate JSON with keys subject, body_html. body_html must be HTML only (no markdown). "
		"Tone and audience should be respected. Keep under the word_count if provided."
	)

	resp = client.chat.completions.create(
		model="gpt-4o-mini",
		messages=[
			{"role": "system", "content": system},
			{"role": "user", "content": json.dumps({"instructions": prompt, "spec": user})},
		],
		response_format={"type": "json_object"},
		temperature=0.7,
	)

	content = resp.choices[0].message.content or "{}"
	try:
		parsed = json.loads(content)
		if "subject" in parsed and "body_html" in parsed:
			return {"subject": parsed["subject"], "body_html": parsed["body_html"]}
	except Exception:
		pass

	return generate_offline(spec)


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(description="Generate email content (AI)")
	group = parser.add_mutually_exclusive_group(required=True)
	group.add_argument("--purpose", type=str, help="Purpose of the email (e.g., 'Onboarding welcome')")
	group.add_argument("--brief-file", type=str, help="Path to a text brief summarizing email goals")
	parser.add_argument("--audience", type=str, default=None)
	parser.add_argument("--tone", type=str, default=None, choices=["friendly", "professional", "casual", "urgent", "playful", "formal"], nargs="?")
	parser.add_argument("--cta", type=str, default=None)
	parser.add_argument("--brand", type=str, default=None)
	parser.add_argument("--word-count", type=int, default=None)
	parser.add_argument("--offline", action="store_true", help="Force offline generation (no OpenAI)")
	return parser.parse_args()


def main() -> None:
	args = parse_args()
	purpose = args.purpose
	if args.brief_file:
		try:
			with open(args.brief_file, "r", encoding="utf-8") as f:
				purpose = f.read().strip()
		except Exception as exc:
			print(json.dumps({"error": f"Failed to read brief file: {exc}"}))
			sys.exit(1)

	spec = EmailSpec(
		purpose=purpose,
		audience=args.audience,
		tone=args.tone,
		cta=args.cta,
		brand=args.brand,
		word_count=args.word_count,
	)

	if args.offline or not (_openai_available and OPENAI_API_KEY):
		result = generate_offline(spec)
	else:
		result = generate_with_openai(spec)

	print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
	main()