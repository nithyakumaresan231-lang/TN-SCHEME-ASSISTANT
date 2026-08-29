"""
app/rag/llm_response.py

Generates the final natural-language response using a LOCAL small model
(llama3.2:1b via Ollama) — confirmed working on the team's machines via
`ollama list`.

Design note: because llama3.2:1b is small (1B params), this module keeps
the LLM's job narrow and template-constrained — it phrases ALREADY-COMPUTED
structured results (from the matcher) into a sentence. It never asks the
model to compute eligibility itself. This keeps output reliable even on
a small model, and is exactly why the hybrid architecture (structured
engine does the reasoning, LLM only phrases it) matters here.
"""
import json
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "llama3.2:1b"


def _call_ollama(prompt: str, timeout: int = 30) -> str:
    """Minimal Ollama call with no external dependency beyond stdlib.
    Swap for the `ollama` python package if preferred — this avoids
    adding a dependency just for one call."""
    payload = json.dumps({
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.2},  # low temperature: we want faithful
                                            # phrasing, not creative variation
    }).encode("utf-8")
    req = urllib.request.Request(OLLAMA_URL, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result.get("response", "").strip()
    except Exception as e:
        # Ollama not running, model not pulled, or timeout — fall back
        # to a template response rather than crashing the pipeline.
        return None


def _template_fallback(scheme_result: dict) -> str:
    """Plain-Python fallback used if the LLM call fails or returns
    something unusable. Keeps the pipeline resilient — important with a
    small model, which fails more often than a 7B model would."""
    name = scheme_result["name_en"]
    if scheme_result["eligible"]:
        return f"You appear eligible for {name} based on the information provided."
    if scheme_result.get("unmatched"):
        reasons = "; ".join(u["condition"] for u in scheme_result["unmatched"])
        return f"You do not currently meet all conditions for {name}. Unmet condition(s): {reasons}."
    return f"Not enough information was provided to confirm eligibility for {name}."


def explain_one_scheme(scheme_result: dict) -> str:
    """Generate a natural-language explanation for ONE scheme result.
    Deliberately one scheme at a time (not a batch of 5) — small models
    lose track of details when asked to summarize multiple items at once."""
    prompt = f"""You are given a scheme name and a list of matched/unmatched eligibility conditions. Write ONE short sentence stating whether the person is eligible, and ONE short sentence explaining why, using ONLY the information given below. Do not add any information not listed.

Scheme: {scheme_result['name_en']}
Eligible: {scheme_result['eligible']}
Matched conditions: {[m['condition'] for m in scheme_result.get('matched', [])]}
Unmatched conditions: {[u['condition'] for u in scheme_result.get('unmatched', [])]}

Response:"""

    output = _call_ollama(prompt)
    if not output:
        return _template_fallback(scheme_result)
    return output


def explain_all_results(match_results: dict) -> dict:
    """Takes the output of check_all_schemes() and attaches a
    natural-language explanation to each eligible/near-miss scheme.
    Caps how many near-misses get LLM calls (cost = time, not money,
    but a 1B model on CPU still takes a moment per call)."""
    output = {"eligible": [], "near_miss": []}

    for s in match_results["eligible"]:
        s = dict(s)
        s["explanation"] = explain_one_scheme(s)
        output["eligible"].append(s)

    for s in match_results["near_miss"][:5]:  # top 5 closest near-misses only
        s = dict(s)
        s["explanation"] = explain_one_scheme(s)
        output["near_miss"].append(s)

    return output


if __name__ == "__main__":
    # Quick manual test — requires `ollama serve` running and
    # `ollama pull llama3.2:1b` already done.
    sample = {
        "scheme_id": "TN001",
        "name_en": "Indira Gandhi National Old Age Pension Scheme (IGNOAPS)",
        "eligible": False,
        "matched": [{"condition": "bpl_status = yes"}, {"condition": "asset_value <= 50000"}],
        "unmatched": [{"condition": "age >= 60", "user_value": 59}],
    }
    print("Testing LLM call (falls back to template if Ollama isn't running)...")
    print(explain_one_scheme(sample))
