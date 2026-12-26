# Qwen3 32B 제주어 번역 실험

하나라봉은 등록 낱말과 일치하는 문장쌍을 먼저 조회한다. 새 문장을 번역할 때 표준어 입력은 구절별로 나누고, Kiwi가 분석한 동사·형용사·명사와 과거·지속·부정·동행·제안·전언·높임 단서를 SQLite FTS로 검색한다. 후보 예문의 뜻과 문법 단서가 일치하는 순서로 짧은 목록을 만들며 유사한 중복 문장을 줄인다. ‘같이 갈래?’의 동사 ‘가다’와 ‘두 갈래’의 명사는 검색 키가 다르다. 제주어 입력에는 기존 원문 검색을 사용한다.

표준어 자유 문장에서는 JIT·AI Hub에서 동사와 어미가 함께 일치하는 실제 문장쌍을 우선한다. 예를 들어 ‘먹고’에 대응하는 ‘먹곡’은 JIT #47648, ‘나오면’에 대응하는 ‘나오민’은 JIT #5411에 있다. 긴 예문은 주변 낱말, 동사 바로 앞의 명사, 시제·높임과 어미를 대조하고, 제주어 쪽에서 대응하는 어절을 식별할 수 있을 때 활용한다. 근거가 부족하면 기존 문맥 검색으로 이어진다. 초안, 부분 재번역, 최종 검토가 같은 문장쌍을 참고한다. ‘나오민’처럼 대응이 확인된 조건형 앞에 어간이 ‘나와민이’처럼 바뀐 경우에는 원문과 그 형태가 함께 쓰인 용례를 다시 조회한다.

표준어에서 제주어로 번역할 때는 명사 뒤의 ‘(이)라서’와 평서형 ‘입니다’를 형태소로 구별한다. 같은 명사가 자료에 없어도 이유와 말높이가 같은 병렬 용례를 찾는다. 초안이 원문을 그대로 돌려주면 마지막 어절, 이어서 시제·높임·종결 어미가 맞는 다른 서술어의 예문을 찾아 다시 번역한다. 주소·고유명사나 실제 자료에서 두 언어의 표기가 같은 문장은 그대로 쓸 수 있다. 마지막 초안에도 표준어 문장이 복사되어 있으면 화면에 그 이유를 표시한다.

## 번역할 때 찾는 사전

`python3 -m hanarabong.models.tools.download_dictionaries`를 프로젝트 루트에서 실행하면 국립국어원 지역어 조사 CSV와 2009년 개정·증보 『제주어사전』 PDF를 `data/`에 저장한다. 내려받은 파일의 SHA-256을 확인하며, 같은 버전이 이미 있으면 다시 받지 않는다. [국립국어원 CSV](https://www.data.go.kr/data/15134718/fileData.do) · [제주도교육청 PDF](https://www.jje.go.kr/underedu/board/view.jje?boardId=BBS_0000493&dataSid=83933&menuCd=DOM_000001002004000000)

운영 서버는 `data/hanarabong-dictionary.jsonl`에서 검수한 2009년 사전과 국립국어원 제주 7개 조사 지역의 응답을 함께 읽는다. 낱말은 책에 실린 풀이를 우선 조회하며, 교육용 대표 표현도 책에서 확인되면 그 표현을 선택한다. 화면의 ‘낱말 뜻’에는 제주어와 뜻을 짝지어 표시한다. 책에 없는 낱말은 기존 사전과 말뭉치 조회로 이어진다. PDF 행에는 인쇄된 표제어, 동음이의어 번호, 뜻풀이, 제주어·표준어 예문, 조사지점, 참조 표제어와 쪽수가 들어 있다. CSV 행에는 조사 항목 번호, 표준어, 지역별 원응답과 낱말 검색에 적합한 대응어가 들어 있다.

사전은 다음 명령으로 다시 만들 수 있다. PDF 분석 도구는 데이터 생성에만 쓴다.

```sh
uv pip install --python training/envs/voxcpm/bin/python --target hanarabong/runtime/dictionary-build-deps pymupdf==1.27.2.3 hypua2jamo==0.7
PYTHONPATH=hanarabong/runtime/dictionary-build-deps training/envs/voxcpm/bin/python -m hanarabong.models.tools.build_jeju_dictionary
```

본문 15~900쪽을 왼쪽 단부터 읽고 옛한글을 유니코드 자모로 변환한다. 교육청 PDF에서 읽히지 않는 글자는 같은 판본의 제주도 배포 PDF에서 확인한 글자와 좌표로 복원한다. 아직 판독이 어려운 항목에는 `issues`를 기록해 PDF 검색에서 제외한다. 설명형 뜻풀이는 제주어 낱말 검색에 쓰고, 표준어 역검색에는 책에서 짧은 대응어를 확인할 수 있는 경우만 넣는다. 두 방향 모두 사전에 실린 예문과 일치하고 번역이 하나로 정해지면 쪽수를 붙여 반환한다. 자유 문장은 JIT·AI Hub 등 기존 용례와 Qwen3 32B V2를 사용한다. 새 사전에서 생성기에 추가하는 단서는 기존 낱말 자료에 없고 짧은 대응어가 하나로 확인된 경우로 한정한다. 표준어 입력에서는 일반 명사만 보충한다. 사전 예문 전체를 자유 문장의 생성 지시에 넣는 방식은 비교 실험 설정에서만 쓴다. 이전 비교를 재현할 때는 `HANARABONG_BOOK_EXPERIMENT=0`으로 CSV 조건, `1`로 전체 사전 조건을 선택한다. [원본 대조 결과와 30개 번역 비교](evaluation/book-2009/README.md)

## 학습 자료와 쓰임

JIT 연구에서 사용한 양방향 병렬문 학습 방식을 참고했다. 원 논문은 별도의 인코더·디코더 Transformer를 학습했다. 이 실험에서는 서비스에서 쓰던 Qwen3 32B를 고정하고 마지막 24개 층의 query·value 투영에만 LoRA를 학습했다. 검토 요청은 기존 Qwen3 32B가 맡는다. [JIT 원 논문 5절](https://aclanthology.org/2020.lrec-1.318/) · [Qwen3 32B 모델 카드](https://huggingface.co/Qwen/Qwen3-32B)

첫 서비스 버전은 JIT 훈련 예문 420쌍, AI Hub 훈련 예문 420쌍, 제주특별자치도 생활방언 260쌍과 제주어학교의 짧은 대조 예문 6쌍을 사용했다. 가족·감정·부탁·반말 제안 같은 생활 대화를 우선 표집했다. 수업 용례는 질문과 진술의 문장부호를 유지해 양방향으로 학습했다. 1,106쌍에서 학습 입력 1,112개를 만들었다. 새로 의뢰한 제주어 화자의 감수는 이번 실험에 포함되지 않았다. [JIT 배포처](https://github.com/kakaobrain/jejueo) · [AI Hub 71558](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71558) · [제주어학교 음식점 회화](https://www.jejueo999.kr/index.php/contents/notice/class?act=view&bd_bcid=notice_class&page=&seq=717)

## 비교 결과

| 평가 | 방향 | 기본 Qwen3 32B | 제주어 어댑터 적용 |
| --- | --- | ---: | ---: |
| 정답 토큰당 음의 로그우도, 낮을수록 좋음 | 표준어 → 제주어 | 2.2634 | 1.4105 |
| 정답 토큰당 음의 로그우도 | 제주어 → 표준어 | 1.2810 | 0.7458 |
| chrF, 높을수록 참조문과 글자 배열이 비슷함 | 표준어 → 제주어 | 29.81 | 43.58 |
| chrF | 제주어 → 표준어 | 27.44 | 48.71 |

로그우도는 JIT 개발 세트 32쌍과 AI Hub 검증 대화 32쌍에서 번역문과 출력 JSON의 정답 토큰을 대상으로 측정했다. chrF는 표준어와 제주어 표기가 서로 다르고 훈련 색인과 수업 예문에도 없는 JIT 테스트 문장 24쌍을 고정해 양방향으로 측정했다. 두 모델에 같은 지시를 주고 검색과 자동 검토를 거치기 전의 번역을 비교했다. 표본이 작으며 구어 자연스러움은 별도의 화자 평가가 필요하다.

같은 24쌍으로 예문 검색의 효과도 따로 비교했다. 서비스의 미세조정 모델, 번역 지시, 어휘 풀이, 생성 설정을 고정하고 초안을 만들 때 전달하는 ‘참고 용례’ 목록만 비우거나 채웠다. 양방향 모두 24개 입력 각각에 검색 예문이 있었다.

| 초안 평가 | 예문 없이 chrF | 검색 예문 포함 chrF | 예문을 넣었을 때 문장별 점수 상승 / 동일 / 하락 |
| --- | ---: | ---: | --- |
| 표준어 → 제주어 | 41.97 | 45.70 | 14 / 2 / 8 |
| 제주어 → 표준어 | 49.99 | 62.46 | 18 / 5 / 1 |

이 점수는 JIT 참조 번역과 글자 배열이 얼마나 겹치는지 측정한다. 자동 검토 전의 결과이고, 이 표본에는 아래 설명문 유형이 없었다.

새 표준어 문장에서 ‘하는 것이다’, ‘해야 한다’, ‘라는 뜻이다’ 같은 문형을 감지하면 설명·의무·정의 중 해당 기능과 말높이를 기준으로 예문을 검색한다. 적합한 예문이 없으면 예문 목록이 비어 있을 수 있다. ‘하다·되다’의 일부 활용에는 JIT 용례에서 확인한 형태를 후보로 제공한다. 설명에 새로 붙은 ‘거 닮아’와 단순한 ‘것이다 → 것이당’ 같은 변경은 다시 번역하고, 두 번 검사를 통과하지 못하면 기존의 재입력 안내를 보여 준다.

## 재실행

서비스 Python에 `kiwipiepy==0.22.2`와 `kiwipiepy-model==0.22.1`을 설치한다. `sh hanarabong/run.sh`가 시작 시 문맥 색인을 확인하고 원본 DB나 색인 버전이 달라지면 새 파일을 완성한 뒤 교체한다.

학습에는 PyTorch 2.8, Transformers 4.57.3, PEFT 0.17.1을 사용했다. 실제 실행에서는 Ollama의 `qwen3:32b` Q4_K_M 가중치를 BF16으로 풀어 GPU 한 장에서 학습했다. 재실행 시 같은 GGUF와 공식 토크나이저를 지정할 수 있다. 이 경로에는 `gguf==0.17.1`과 전체 가중치를 풀 수 있는 호스트 메모리가 필요하다. 동일한 가중치에서 변환한 Hugging Face 형식 BF16 디렉터리가 있으면 `--base`에 지정하고 `--gguf`를 생략할 수 있다. 학습률은 0.0001, rank는 16, alpha는 32, 배치 크기는 6이다. 학습 출력에는 새 디렉터리를 지정한다.

```sh
python -m hanarabong.models.tools.train_translation --base "$QWEN_TOKENIZER_DIR" --gguf "$QWEN_BASE_GGUF" --output "$ADAPTER_DIR"
```

서빙 모델은 llama.cpp의 LoRA 변환기와 `llama-export-lora`로 어댑터를 원본 GGUF에 합친 후 등록했다. 변환에 사용한 llama.cpp 커밋은 `f8caa5ea30b5775512906ae3b7ee53b21a7a6e1d`다. 다음 명령은 프로젝트 루트에서 실행하며 디렉터리 변수에는 절대 경로를 사용한다. Ollama 실행 파일이 PATH에 있고 `qwen3:32b`가 등록되어 있어야 한다.

```sh
python "$LLAMA_CPP/convert_lora_to_gguf.py" --base "$QWEN_TOKENIZER_DIR" --outtype f16 --outfile "$ADAPTER_DIR/adapter.gguf" "$ADAPTER_DIR"
"$LLAMA_EXPORT_LORA" -m "$QWEN_BASE_GGUF" --lora "$ADAPTER_DIR/adapter.gguf" -o "$ADAPTER_DIR/qwen3-jeju.gguf"
export OLLAMA_HOST=127.0.0.1:18765
ollama show --modelfile qwen3:32b | sed 's|^FROM .*|FROM ./qwen3-jeju.gguf|' > "$ADAPTER_DIR/Modelfile"
ollama create hanarabong-qwen3:32b-jeju-v1 -f "$ADAPTER_DIR/Modelfile"
printf '%s\n' 'hanarabong-qwen3:32b-jeju-v1' > hanarabong/runtime/translation-model.txt
sh hanarabong/run.sh
```

`HANARABONG_TRANSLATION_MODEL`을 직접 지정하면 활성 모델 파일보다 우선한다. 둘 다 비어 있으면 기본 Qwen3 32B를 사용한다. 모델 선택은 서버 프로세스가 시작할 때 반영된다. chrF 비교에는 `sacrebleu==2.5.1`을 사용한다.

```sh
HANARABONG_TRANSLATION_MODEL=qwen3:32b python -m hanarabong.models.tools.evaluate_translation --output hanarabong/runtime/eval-base.json
HANARABONG_TRANSLATION_MODEL=hanarabong-qwen3:32b-jeju-v1 python -m hanarabong.models.tools.evaluate_translation --output hanarabong/runtime/eval-dialogue.json
```

어댑터와 평가 원문은 학습 서버의 `hanarabong/runtime/`에 저장한다. 실제 실행의 safetensors 어댑터 SHA-256은 `80e830d881a5890934697a641bbf1f610d63cc606194997aa76c012b184c21c3`이다.

## 생활 대화 추가 학습 v2

2026년 11월 20일 하나라봉의 양방향 문장 번역에 `hanarabong-qwen3:32b-jeju-v2`를 적용했다.

기존 v1 어댑터에서 이어서 학습한 모델을 Ollama에 `hanarabong-qwen3:32b-jeju-v2`로 등록했다. AI Hub 학습 녹음 40건에서 실제 발화 4개씩을 선정했다. 같은 녹음에서 발화 의도와 문장 유형이 다양하도록 골랐다. JIT에서는 전달 부탁, 직접 부탁, 의도 조건, 과거 진술, 단정·의무, 추측, 제안·의향, 이유의 대응 표현을 양쪽에서 확인할 수 있는 132쌍을 자동 선별했다. 이번 실험에 별도의 화자 교정이나 신규 녹음은 포함하지 않았다.

새 자료 292쌍을 양방향으로 제시하고 기존 학습 예시 96개를 섞었다. 총 680개 중 215개에는 입력 쪽 문형으로 고른 다른 학습 문장쌍을 참고 예문으로 제공했다. 학습률 0.000035, 유효 배치 6, 마이크로배치 2로 한 번 순회해 114회 업데이트했다. 이전 실험의 검증 64쌍에서 토큰당 음의 로그우도는 표준어→제주어 1.4116에서 1.3132, 제주어→표준어 0.7455에서 0.7054로 내려갔다.

AI Hub 검증 녹음 10건에서 4발화씩 따로 평가했다. 추가 학습 녹음 40건과 이 검증 녹음 사이에 겹치는 화자 ID와 수집 질문문은 없었다. 평가한 40쌍을 정규화해 전체 검색 색인과 대조했을 때 두 언어 모두 일치 문장이 없었다. 평가에는 서비스의 예문 검색과 생성 지시를 적용하고 자동 검토 전 첫 번역을 비교했다. JIT 24쌍은 이전 실험과 동일한 입력과 생성 지시로 검색 없이 비교했다.

| chrF 평가 | 방향 | v1 | v2 |
| --- | --- | ---: | ---: |
| AI Hub 생활 대화 40쌍, 예문 검색 | 표준어 → 제주어 | 48.94 | 49.30 |
| AI Hub 생활 대화 40쌍, 예문 검색 | 제주어 → 표준어 | 64.44 | 63.40 |
| JIT 24쌍, 예문 없이 생성 | 표준어 → 제주어 | 43.58 | 43.90 |
| JIT 24쌍, 예문 없이 생성 | 제주어 → 표준어 | 48.71 | 52.73 |

생활 대화의 v2−v1 차이를 녹음 단위로 2,000회 쌍체 재표집한 95% 백분위 구간은 표준어→제주어 [−1.04, 2.06], 제주어→표준어 [−2.75, 0.42]였다. 서비스 검토까지 거치는 별도 점검에서 v2는 ‘동생신디도’를 ‘동생이니까’로 바꾸는 오류를 통과시켰다. 현장 감수용 `runtime/제주어_번역_블라인드_평가.csv`에는 모델을 가리고 문항마다 제시 순서를 섞은 번역 80건이 들어 있다. 같은 대화 번호와 직전 발화는 평가자에게만 제공한다. 각 평가자가 사본에 뜻·높임·자연스러움을 기록한 뒤 같은 이름의 `.key.json`과 대조할 수 있다.

학습 서버에서 아래 명령을 실행하는 기준 경로는 `hanarabong/`이다. v2의 데이터 목록은 녹음과 발화 번호, JIT 문장쌍의 해시로 고정했다. 첫 명령은 로컬 원자료에서 동일한 목록과 문장을 복원해 SHA-256을 확인한다. 학습과 평가 결과는 각각 새 경로에 기록한다.

```sh
../training/envs/voxcpm/bin/python prepare_situation_training.py --output runtime/rebuilt-v2.json
PYTHONPATH=runtime/lora-deps ../training/envs/qwen/bin/python train_translation.py \
  --base runtime/qwen-local-bf16 --continue-adapter runtime/jeju-lora-dialogue \
  --situations runtime/rebuilt-v2.json --lr 0.000035 --batch 6 --micro-batch 2 \
  --output runtime/jeju-lora-v2-repeat
HANARABONG_TRANSLATION_MODEL=hanarabong-qwen3:32b-jeju-v2 PYTHONPATH=runtime/eval-deps \
  ../training/envs/voxcpm/bin/python evaluate_situations.py \
  --manifest runtime/rebuilt-v2.json --output runtime/v2-repeat-drafts.jsonl
```

이번 어댑터는 `runtime/jeju-lora-situations-v2/adapter_model.safetensors`에 저장했으며 SHA-256은 `d7bf00e74105f4b129bbaab4e2fabf11d33cdbb175ba13fb657038921175a74f`이다.
