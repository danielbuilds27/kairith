"""Gateway-ul HTTP, compatibil OpenAI.
Faza: F5. Curriculum: 9.1, 9.2. Roadmap: N39, N40. Instalare: uv sync --extra server

Ce face, pe scurt:
  POST /v1/chat/completions
    1. autentifică clientul și stabilește entitatea (nu din ce declară clientul);
    2. calea rapidă: citește decizia curentă din store; dacă e „blocare”, răspunde 429;
    3. trimite cererea la LLM, nemodificată;
    4. pune evenimentul în coadă (calea asincronă) și întoarce răspunsul.

TODO(F5, modul 9.2): implementează create_app() cu FastAPI, după pașii de mai sus.
Decide explicit ce faci la eroare: fail-open (disponibilitate) sau fail-closed (siguranță).
"""


def create_app():
    raise NotImplementedError("Faza F5: vezi modulul 9.2 din curriculum.")
