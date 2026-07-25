import random
from datetime import datetime

def sample_alerts(limit=5):
    kinds = ['Email Alert', 'Firewall', 'User Login', 'Malware Detected', 'Phishing Report']
    alerts = []
    for _ in range(limit):
        alerts.append({
            'time': datetime.utcnow(),
            'type': random.choice(kinds),
            'severity': random.choice(['Low','Medium','High']),
            'summary': 'Sample alert for demo',
        })
    return alerts
