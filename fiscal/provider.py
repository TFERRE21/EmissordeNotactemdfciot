"""Adaptador inicial Focus NFe. Não é um emissor completo nem uma API pública."""
import json
import urllib.request
import urllib.error
import urllib.parse
import base64
import re

class FiscalProvider:
    ENDPOINTS = {"nfe", "nfse", "cte", "mdfe"}
    def __init__(self, token: str, environment: str = "homologacao", *, production_enabled: bool = False):
        if not token:
            raise ValueError("Token fiscal obrigatório")
        if environment not in ("homologacao", "producao"):
            raise ValueError("Ambiente inválido")
        if environment == "producao" and not production_enabled:
            raise PermissionError("Produção bloqueada")
        self.base = ("https://api.focusnfe.com.br/v2/" if environment == "producao"
                     else "https://homologacao.focusnfe.com.br/v2/")
        self.auth = "Basic " + base64.b64encode((token + ":").encode()).decode()

    def _request(self, kind, reference, payload=None):
        if kind not in self.ENDPOINTS or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", reference):
            raise ValueError("Tipo ou referência inválidos")
        url = self.base + kind
        if payload is None:
            url += "/" + reference
        else:
            url += "?" + urllib.parse.urlencode({"ref": reference})
        request = urllib.request.Request(url, data=None if payload is None else json.dumps(payload).encode(),
            headers={"Authorization": self.auth, "Content-Type": "application/json", "Accept": "application/json"},
            method="GET" if payload is None else "POST")
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return {"http_status": response.status, "provider_response": json.load(response)}
        except urllib.error.HTTPError as exc:
            return {"http_status": exc.code, "provider_response": json.loads(exc.read())}
        # Network errors propagate: caller must reconcile by reference before resending.

    def submit(self, kind, reference, payload):
        if not isinstance(payload, dict) or not payload:
            raise ValueError("Dados fiscais obrigatórios")
        return self._request(kind, reference, payload)

    def query(self, kind, reference):
        return self._request(kind, reference)
