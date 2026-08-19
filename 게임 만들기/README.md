# Character Studio

캐릭터별 LoRA를 학습하고 표정·행동·소품이 포함된 일러스트 장면을 만드는 Windows 개인용 로컬 웹앱입니다.

## 시작하기

1. PowerShell에서 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`를 한 번 실행합니다.
2. `setup.ps1`을 실행해 Python/React 의존성과 프런트엔드를 설치합니다.
3. `start.ps1`을 실행합니다. 브라우저에서 `http://127.0.0.1:8765`가 열립니다.
4. 설정에서 Replicate API 토큰과 Replicate 사용자 이름을 저장합니다.
5. 서로 다른 각도와 구도의 캐릭터 이미지 10~20장을 등록하고 LoRA 학습을 시작합니다.

토큰은 Windows DPAPI로 현재 Windows 사용자에게 묶어 암호화됩니다. 캐릭터 원본, 생성 결과, SQLite 데이터는 `data/`에 저장됩니다. 해당 폴더을 백업하면 로컬 작업을 보존할 수 있습니다.

## 개발

- 백엔드: `.venv\Scripts\python -m uvicorn backend.main:app --reload --port 8765`
- 프런트엔드: `pnpm dev`
- 백엔드 테스트: `.venv\Scripts\python -m pytest`
- 프런트엔드 빌드: `pnpm build`

Replicate의 trainer 입력 스키마가 변경될 경우 설정의 Trainer 모델과 `backend/providers.py`의 학습 입력을 함께 맞춰야 합니다.

