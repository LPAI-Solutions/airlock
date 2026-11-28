"""Neutrales Beispiel für den Messrahmen: Wörter zählen. Vor Ort durch die echten Varianten ersetzen."""


def basis(eingabe):
    return len(eingabe.split(" "))          # naiv: scheitert an Doppel-Leerzeichen, Tab, leer, None


def loesung(eingabe):
    return len(eingabe.split()) if eingabe else 0
