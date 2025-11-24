# app/services/llm_prompt_builder.py

def build_llm_prompt(user_prompt: str, dropdowns: dict) -> str:
    """
    Build a single prompt string for the LLM that is aware of the FDA dropdowns.

    The function takes the user's natural-language request and a dictionary of
    available dropdowns (field name -> options) and embeds them into a
    formatted instruction block. The instructional text is intentionally kept
    in German to match the rest of your system’s prompts.

    Returns:
        str: A prompt string ready to be sent to the LLM.
    """
    # Base instruction with the user’s request
    prompt = f"""Du hilfst bei der Auswahl von Filtern auf einer FDA-Seite.

Der Benutzerwunsch ist: "{user_prompt}"

Folgende Dropdowns stehen zur Auswahl:
"""
    # Enumerate dropdowns and their options in a compact, readable format
    for name, options in dropdowns.items():
        prompt += f"\n- {name}: {options}"
    
    # Conclude with explicit JSON output instructions
    prompt += """

Welche konkreten Werte würdest du setzen, um den Wunsch zu erfüllen?
Gib die Ausgabe bitte im JSON-Format wie folgt zurück:

{
  "issuing_office": "...",
  "letter_issue_range": "...",
  "letter_type": "...",
  "change_date_range": "...",
  "letter_issue_year": "..."
}
Falls ein Filter nicht nötig ist, setze ihn auf null.
"""

    return prompt
