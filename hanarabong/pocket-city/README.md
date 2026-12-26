# 제주 둘러보기 미니어처

[places/](places/) 아래에 장소별 원본이 있습니다. 현재 장소 ID는 `iho`, `gwandeok`, `seongeup`, `jeongbang`, `seongsan`, `yongmeori`, `handam`, `hyeopjae`, `hallim`, `hallasan`입니다.

| 수정할 내용 | 위치 |
| --- | --- |
| 지도 핀, 장소 이름과 상단 소개 | [public/explore.js](../public/explore.js) |
| 장소 소개, 시점 버튼, 풍경 설명 | 각 장소의 `city.json` |
| 미니어처 지형, 건물, 출처 | 각 장소의 `scene.json`, `landmarks.js`, `sources.md`와 해당 장소의 지형 자료 |
| 모든 장소에 쓰는 화면과 풍경 선택 | [viewer.html](viewer.html), [landscapes.js](landscapes.js) |
| 완성된 미니어처와 썸네일 | [public/assets/](../public/assets/) |

예를 들어 협재의 설명은 [협재 설정](places/hyeopjae/city.json)에서 수정합니다. 장소 상단 소개를 바꾸면 지도 설정의 `intro`와 장소 설정의 `place`를 함께 맞춥니다.

프로젝트 루트에서 아래 명령을 차례로 실행하면 서버판에 협재 미니어처가 반영되고 오프라인판도 갱신됩니다. 미니어처 빌드에는 Pocket City 스킬, FontTools와 Brotli가 필요합니다.

```sh
training/envs/voxcpm/bin/python hanarabong/pocket-city/build.py --place hyeopjae
python3 hanarabong/make_portable.py
```

스킬을 다른 디렉터리에 설치했다면 `--skill`로 경로를 지정할 수 있습니다. 지원하는 장소는 `--help`에서 확인할 수 있습니다.
