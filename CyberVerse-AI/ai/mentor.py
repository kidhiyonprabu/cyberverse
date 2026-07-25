import json
import os
import random
import ssl
import urllib.request

# Mentor service. Uses a rule-based fallback but will call OpenAI's API
# if `OPENAI_API_KEY` is set in the environment. This keeps the project
# runnable offline while allowing easy integration for demos.

OPENAI_KEY = os.environ.get('OPENAI_API_KEY')

try:
    import requests
except ImportError:
    requests = None

FALLBACK_TEMPLATES = {
    'phishing': [
        "Phishing is a social engineering attack that tries to trick you into sharing credentials or clicking malicious links.",
        "Always verify sender addresses, avoid unexpected attachments, and report suspicious emails to the SOC."
    ],
    'ransomware': [
        "Ransomware encrypts files and demands payment for recovery. The safest response is to isolate the infected machine and restore from backups.",
        "Focus on containment: disconnect affected systems, notify your incident response team, and preserve evidence for investigation."
    ],
    'password': [
        "Strong password practices use long passphrases, unique credentials per account, and a password manager.",
        "Multi-factor authentication is the best defense when passwords are compromised or stolen."
    ],
    'usb': [
        "Unknown USB drives are risky. Scan them in a safe environment or do not connect them at all.",
        "Treat removable media as untrusted and always verify its origin before use."
    ],
    'malware': [
        "Malware can hide in attachments, downloads, or rogue software. Use antivirus tools and avoid unknown files.",
        "If malware is suspected, isolate the system, then scan, remove, and restore from clean backups."
    ],
    'soc': [
        "A SOC monitors alerts and triages incidents. Prioritize threats by severity and investigate anomalies quickly.",
        "SOC teams use logging, alerts, and threat intel to stop attacks before they spread."
    ],
    'incident': [
        "Incident response starts with detection, containment, eradication, and recovery.",
        "Document every step during an incident so you can improve detection and prevention afterward."
    ],
    'default': [
        "That is a great security question. Focus on user awareness, strong configurations, and incident response planning.",
        "Security is layered: combine training, monitoring, access controls, and response procedures for better protection."
    ]
}

KEYWORD_CATEGORIES = {
    'phishing': ['phish', 'email', 'spoof', 'link', 'credential'],
    'ransomware': ['ransom', 'ransomware', 'encrypt', 'payment'],
    'password': ['password', 'passphrase', 'mfa', 'two-factor', '2fa'],
    'usb': ['usb', 'flash drive', 'removable'],
    'malware': ['malware', 'virus', 'trojan', 'worm', 'spyware'],
    'soc': ['soc', 'security operations', 'alert', 'log', 'monitor'],
    'incident': ['incident', 'response', 'recover', 'containment']
}


def _fallback_answer(question: str) -> str:
    if not question:
        return "Ask me anything about cybersecurity, and I will help you understand the risk and best response."
    q = question.lower()
    for category, keys in KEYWORD_CATEGORIES.items():
        if any(key in q for key in keys):
            return random.choice(FALLBACK_TEMPLATES.get(category, FALLBACK_TEMPLATES['default']))
    return random.choice(FALLBACK_TEMPLATES['default'])


def query_mentor(question: str) -> str:
    if not OPENAI_KEY or requests is None:
        return _fallback_answer(question)

    try:
        url = 'https://api.openai.com/v1/chat/completions'
        headers = {
            'Authorization': f'Bearer {OPENAI_KEY}',
            'Content-Type': 'application/json'
        }
        payload = {
            'model': 'gpt-4o-mini',
            'messages': [
                {'role': 'system', 'content': 'You are a friendly cyber security mentor.'},
                {'role': 'user', 'content': question}
            ],
            'max_tokens': 300,
            'temperature': 0.2
        }
        if requests is not None:
            resp = requests.post(url, headers=headers, json=payload, timeout=10)
            resp.raise_for_status()
            data = resp.json()
        else:
            data_bytes = json.dumps(payload).encode('utf-8')
            req = urllib.request.Request(url, data=data_bytes, headers=headers, method='POST')
            context = ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=10, context=context) as resp:
                data = json.loads(resp.read().decode('utf-8'))
        return data['choices'][0]['message']['content'].strip()
    except Exception:
        return _fallback_answer(question)
