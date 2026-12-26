# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Fábio Scheffer Moraes
"""O erro e a descricao de um backup, usados pela leitura."""
from dataclasses import dataclass


class ErroBackup(Exception):
    """Falha esperada ao ler o backup; `codigo` escolhe a mensagem."""

    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = detail


@dataclass
class DescobertaDeBackup:
    path: str
    device_name: str
    product_name: str
    last_backup_ts: int
    encrypted: bool
