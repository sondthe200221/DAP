import json
import httpx
from vietlegal.local_models import OllamaGenerator


def test_ollama_uses_configured_context_and_output_budget(monkeypatch):
    real_client = httpx.Client
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={'message': {'content': 'Theo căn cứ [E1].'}})

    monkeypatch.setattr(httpx, 'Client', lambda **kwargs: real_client(
        **kwargs, transport=httpx.MockTransport(respond)))
    generator = OllamaGenerator({'base_url': 'http://127.0.0.1:11434',
        'model': 'qwen2.5:7b', 'num_ctx': 4096, 'num_predict': 768})
    answer = generator('Câu hỏi', {'E1': {'article_title': 'Nguồn', 'excerpt': 'Nội dung'}})
    assert answer == 'Theo căn cứ [E1].'
    assert requests[0]['model'] == 'qwen2.5:7b'
    assert requests[0]['options']['num_ctx'] == 4096
    assert requests[0]['options']['num_predict'] == 768
    assert requests[0]['stream'] is False
