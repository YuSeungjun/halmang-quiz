# 하나라봉 모델

| 찾는 작업 | 파일 |
| --- | --- |
| 입력 문장 번역, 로컬 모델 호출 | [translation.py](translation.py) |
| 말뭉치 예문 검색과 사전 조회 | [retrieval.py](retrieval.py), [dictionary_retrieval.py](dictionary_retrieval.py), [book_lexicon.py](book_lexicon.py) |
| 번역 문형과 검토 근거 | [translation_phrases.py](translation_phrases.py), [translation_evidence.py](translation_evidence.py), [resources/](resources/) |
| 문장 낭독과 음성 합성 | [speech.py](speech.py) |
| 사전 준비, 학습, 평가, 퀴즈 음성 생성 | [tools/](tools/) |

명령은 프로젝트 루트에서 실행합니다. 예를 들어 학습 옵션은 다음 명령으로 확인할 수 있습니다.

```sh
python3 -m hanarabong.models.tools.train_translation --help
```

프로젝트와 앱의 기준 경로는 [paths.py](../paths.py)에서 정합니다. 기존 `python hanarabong/train_translation.py` 같은 명령도 같은 구현으로 연결됩니다. 앱은 `hanarabong/runtime/`에서 번역 색인과 활성 모델 이름을 읽습니다. 사전 원본은 프로젝트의 `data/`, 음성 모델 체크포인트는 `training/runs/`, 퀴즈 낭독 음성은 `hanarabong/audio/`에 있습니다.

모델 테스트는 서비스용 Python으로 실행합니다.

```sh
training/envs/voxcpm/bin/python -m unittest hanarabong.test_translation hanarabong.test_book_audit
```

학습 환경과 실험 재현 명령은 [번역 모델 기록](../TRANSLATION.md)에 있습니다.
