# -*- coding: utf-8 -*-
"""Limpieza compartida compatible con Python 2.7 y 3."""
import re
import unicodedata


def clean_text(text, limit):
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'<think\b[^>]*>.*?(?:</think>|$)', ' ', text, flags=re.S | re.I)
    text = re.sub(r'```.*?```', ' ', text, flags=re.S)
    text = re.sub(r'<[^>]*>', ' ', text)
    text = re.sub(r'https?://\S+', ' ', text)
    # Eliminar órdenes de marcado NAOqi completas y TODAS las barras invertidas.
    text = re.sub(r'\\[^\\\r\n]*\\', ' ', text)
    text = ''.join(c if (unicodedata.category(c)[0] in 'LN' or c in ' .,;:!?¿¡()-')
                   else ' ' for c in text)
    return ' '.join(text.split())[:limit].strip()
