from pathlib import Path


model_path = Path("/app/model.py")
source = model_path.read_text()

temperature_line = '        "temperature": params.get("temperature", OpenAIInteractive.TEMPERATURE)\n'
replacement = (
    '        "temperature": params.get("temperature", OpenAIInteractive.TEMPERATURE),\n'
    '        "max_tokens": int(params.get("max_tokens") or OpenAIInteractive.MAX_TOKENS),\n'
)
if source.count(temperature_line) != 1:
    raise SystemExit("unexpected upstream request parameter block")
source = source.replace(temperature_line, replacement, 1)

responses_line = '    NUM_RESPONSES = int(os.getenv("NUM_RESPONSES", 1))\n'
max_tokens_line = '    MAX_TOKENS = int(os.getenv("OPENAI_MAX_TOKENS", "512"))\n'
if source.count(responses_line) != 1:
    raise SystemExit("unexpected upstream model settings block")
source = source.replace(responses_line, responses_line + max_tokens_line, 1)

model_path.write_text(source)
