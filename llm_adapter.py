# Module 3 and module 6 already use the SAME flat command shape:
#   {"action": "open", "target": "app", "name": "firefox", "path": ..., "url": ..., "value": ...}
# so the adapter only drops the empty fields and returns a plain list of dicts.
from project_linuxa import extract_information


def llm_real(text):
    result = extract_information(text)
    if result is None:
        return None                                  # the model or the parser failed (an error)

    # an empty list means: the model understood nothing it can run (unsupported request)
    return [c.model_dump(exclude_none=True) for c in result.commands]
