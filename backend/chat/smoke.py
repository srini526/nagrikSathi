"""Check the configured Cloudflare models using public sample inputs."""

import asyncio

import httpx

from .models import Classification
from .providers import ProviderError, Settings, WorkersAI


async def main() -> int:
    async with httpx.AsyncClient(follow_redirects=False) as client:
        provider = WorkersAI(Settings(), client)
        if not provider.enabled:
            print('BLOCKED: Cloudflare account ID or API token is missing or invalid in configuration.')
            return 2

        failures = 0
        try:
            vectors = await provider.embed(['Maharashtra pension', 'महाराष्ट्र पेन्शन योजना'])
            print(f'Embeddings PASS: {len(vectors)} vectors with {len(vectors[0])} dimensions.')
        except ProviderError as error:
            print(f'Embeddings FAIL: {error}')
            failures += 1

        try:
            answer = await provider.structured(
                'Classify this public smoke test as scheme_discovery with detected language mr.',
                {'message': 'मला पेन्शन योजनेची माहिती पाहिजे'}, Classification,
            )
            if answer.intent != 'scheme_discovery' or answer.detected_language != 'mr':
                raise ProviderError('Workers AI returned an unexpected classification')
            print('LLM PASS: validated Marathi scheme-discovery classification.')
        except ProviderError as error:
            print(f'LLM FAIL: {error}')
            failures += 1
        return int(failures > 0)


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main()))
