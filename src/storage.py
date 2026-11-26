"""Leitura e gravacao no Supabase pela API REST (PostgREST).

Usamos HTTP puro em vez de uma biblioteca de Postgres: assim a Lambda
nao tem dependencias externas e o deploy e so um .zip com estes arquivos.
"""

import json
import urllib.request


class SupabaseClient:
    def __init__(self, url: str, secret_key: str, timeout: int = 15):
        self.base_url = url.rstrip("/") + "/rest/v1"
        self.timeout = timeout
        self.headers = {
            "apikey": secret_key,
            "Content-Type": "application/json",
        }
        # Chaves antigas (service_role JWT, comecam com "eyJ") tambem pedem o Authorization.
        if secret_key.startswith("eyJ"):
            self.headers["Authorization"] = f"Bearer {secret_key}"

    def _request(self, method: str, path: str, body=None, extra_headers=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {**self.headers, **(extra_headers or {})}
        request = urllib.request.Request(
            self.base_url + path, data=data, headers=headers, method=method
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            content = response.read()
            return json.loads(content) if content else None

    def get_active_products(self) -> list[dict]:
        """Produtos com active = true. Equivale a:
        SELECT product_id, name FROM products WHERE active = true ORDER BY product_id
        """
        return self._request(
            "GET", "/products?select=product_id,name&active=eq.true&order=product_id"
        )

    def get_latest_changes(self) -> list[dict]:
        """Linhas da view price_latest_change (1 por produto: ultima coleta x anterior x menor de 60 dias)."""
        return self._request("GET", "/price_latest_change?select=*&order=product_id")

    def insert_price_rows(self, rows: list[dict]) -> None:
        """Insere varias linhas em price_history numa unica requisicao."""
        if rows:
            self._request(
                "POST", "/price_history", body=rows,
                extra_headers={"Prefer": "return=minimal"},  # nao devolve as linhas inseridas
            )
