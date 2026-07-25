import math

def estimate_crack_time(password: str) -> str:
    # Very rough entropy-based estimator
    pool = 0
    if any(c.islower() for c in password):
        pool += 26
    if any(c.isupper() for c in password):
        pool += 26
    if any(c.isdigit() for c in password):
        pool += 10
    if any(not c.isalnum() for c in password):
        pool += 32
    if pool == 0:
        return 'Instant'
    entropy = math.log(pool ** len(password), 2)
    # assume 10^9 guesses per second
    seconds = 2 ** entropy / 1e9
    units = [ ('years', 3600*24*365), ('days',3600*24), ('hours',3600), ('minutes',60), ('seconds',1) ]
    for name, val in units:
        if seconds >= val:
            return f"{seconds/val:.1f} {name}"
    return f"{seconds:.2f} seconds"
