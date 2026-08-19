from abc import ABC, abstractmethod
from pathlib import Path
import asyncio
import httpx
import shutil

class ProviderError(Exception):
    def __init__(self, code, message, retryable=False):
        super().__init__(message); self.code = code; self.retryable = retryable

def classify(exc):
    text = str(exc).lower()
    if "401" in text or "authentication" in text or "token" in text: return ProviderError("authentication", "Replicate API 토큰을 확인하세요.")
    if "402" in text or "billing" in text or "credit" in text: return ProviderError("billing", "Replicate 결제 수단이나 사용 한도를 확인하세요.")
    if "safety" in text or "moderation" in text: return ProviderError("content_rejected", "콘텐츠 정책으로 요청이 거절되었습니다.")
    if "timeout" in text or "network" in text or "connect" in text: return ProviderError("network", "네트워크 연결이 불안정합니다.", True)
    return ProviderError("provider", str(exc))

class TrainingProvider(ABC):
    @abstractmethod
    def start(self, archive, owner, model_name, trigger_word): ...
    @abstractmethod
    def get(self, job_id): ...

class ImageGenerationProvider(ABC):
    @abstractmethod
    def start(self, model, prompt, seed, aspect_ratio): ...
    @abstractmethod
    def get(self, job_id): ...

class ReplicateProvider(TrainingProvider, ImageGenerationProvider):
    def __init__(self, token, trainer="replicate/fast-flux-trainer"):
        if not token: raise ProviderError("authentication", "설정에서 Replicate API 토큰을 먼저 저장하세요.")
        import replicate
        self.client = replicate.Client(api_token=token)
        self.trainer = trainer

    def ensure_model(self, owner, name):
        try: self.client.models.get(owner, name)
        except Exception:
            self.client.models.create(owner=owner, name=name, visibility="private", hardware="cpu", description="Character Studio private LoRA")

    def start_training(self, archive, owner, model_name, trigger_word):
        try:
            self.ensure_model(owner, model_name)
            with open(archive, "rb") as stream:
                uploaded = self.client.files.create(stream)
            training = self.client.trainings.create(
                version=self.trainer,
                destination=f"{owner}/{model_name}",
                input={"input_images": uploaded.urls["get"], "trigger_word": trigger_word, "lora_type": "subject", "steps": 1000},
            )
            return training.id
        except Exception as exc: raise classify(exc)

    def start(self, *args):
        if len(args) == 4: return self.start_training(*args)
        return self.start_generation(*args)

    def get_training(self, job_id):
        try:
            job = self.client.trainings.get(job_id)
            output = job.output or {}
            version = output.get("version") if isinstance(output, dict) else None
            return {"status": job.status, "logs": job.logs or "", "error": job.error, "model_version": version}
        except Exception as exc: raise classify(exc)

    def start_generation(self, model, prompt, seed, aspect_ratio):
        try:
            prediction = self.client.predictions.create(model=model, input={"prompt": prompt, "seed": seed, "aspect_ratio": aspect_ratio, "num_outputs": 1, "output_format": "png"})
            return prediction.id
        except Exception as exc: raise classify(exc)

    def get(self, job_id):
        try:
            job = self.client.predictions.get(job_id)
            output = job.output
            url = None
            if isinstance(output, list) and output: url = str(output[0])
            elif output: url = str(output)
            return {"status": job.status, "error": job.error, "url": url}
        except Exception as exc: raise classify(exc)

    def download(self, url, destination):
        try:
            with httpx.stream("GET", url, timeout=90, follow_redirects=True) as response:
                response.raise_for_status()
                with open(destination, "wb") as target:
                    for chunk in response.iter_bytes(): target.write(chunk)
        except Exception as exc: raise classify(exc)
