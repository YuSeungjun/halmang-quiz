# 한라산 백록담

- 모형의 중심은 북위 33.36155°, 동경 126.53270°다. 북쪽을 위로 두고 가로세로 1,000m를 담았다. 지도 핀은 [한라산 정상](https://www.openstreetmap.org/node/8334051398)에 두었다. [동능 정상](https://www.openstreetmap.org/node/7036109099)과 [백록담 정상석](https://www.openstreetmap.org/node/11124187422)은 핀에서 동쪽으로 떨어져 있다.
- 수면의 윤곽은 [백록담 수역](https://www.openstreetmap.org/way/199548046)에서, 계단과 길은 [OpenStreetMap](https://www.openstreetmap.org/copyright)의 선형에서 가져왔다. 원본 지도 시점은 `osm.json`에 기록했다. [한라산국립공원 관음사 탐방로 안내](https://visithalla.jeju.go.kr/contents/contents.do?id=62&language=ko_KR)에서 동능으로 이어지는 탐방로를 확인했다. 출입 제한으로 표시된 길은 그리지 않았다.
- 땅의 높이는 [Mapzen / USGS Skadi N33E126](https://s3.amazonaws.com/elevation-tiles-prod/skadi/N33/N33E126.hgt.gz)의 약 30m 간격 표본을 보간했다. [고도 자료 출처](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). 고도 격자에서 능선을 찾고, 물가에서 지형이 수면과 이어지도록 높이를 맞췄다. 모형의 높이 기준점은 해발 1,660m다.
- [제주관광공사의 백록담 사진과 설명](https://www.visitjeju.net/kr/detail/view?contentsid=CNTS_000000000019970)과 [Esri World Imagery](https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9)에서 분화구의 형태와 풀밭, 드러난 바위, 겨울 눈의 분포를 확인했다. 초지의 색, 바위 결, 한 장면에 보이는 물과 눈의 양은 그림으로 표현했다.
- [정상석 현장 사진](https://www.chosun.com/national/regional/2024/07/04/FCPJJQYMY5ECDA65OZLNILTDMU/)을 보고 돌의 비대칭 윤곽과 세로 글씨 ‘白鹿潭’을 그렸다. 데크와 난간의 치수, 눈높이 카메라의 거리, 탐방객 움직임은 삽화에 맞춰 정했다. 공식 사진이나 항공사진 픽셀은 배포 파일에 포함하지 않았다.
- 지형을 다시 만들려면 Shapely 2.1 이상에서 `prepare_terrain.py N33E126.hgt.gz`를 실행한다. 저장된 1km 구역은 Pocket City의 일반 권장 크기보다 넓다. 지형을 바꿀 때는 프로젝트 루트에서 `training/envs/voxcpm/bin/python hanarabong/pocket-city/build.py --place hallasan`으로 조립한 뒤 오프라인 HTML을 갱신한다.
