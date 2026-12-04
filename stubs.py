# Fake version of the module that is not delivered yet (module 7).
# Modules 5 and 6 are real now (security_validator.py and os_executor.py).


def ask_confirmation_stub(message):
    # module 7 (fake): asks in the terminal
    try:
        answer = input(message + " (y/n): ")
    except EOFError:
        return False          # no terminal to ask in (background mode): cancel for safety
    return answer.strip().lower() == "y"
