# 리깅된 3D 모델 12종 (2026-12-07, 어깨 늘어남 수정본)

원본 `attachments/2026-12-07/*.glb`(정적 메시, skins 0 / animations 0)을 Blender 4.2.3 헤드리스에서
자동 리깅해 내보낸 파일입니다. 1차 5종에 이어 신규 7종을 같은 파이프라인으로 추가했습니다.

> **2026-12-07 수정** — 팔을 들 때 어깨·상박 메쉬가 수평으로 늘어나던 결함을 12종 전부에서 고쳤습니다
> (아래 「어깨 늘어남 수정」). 이전 `_rigged.glb`는 이 수정본으로 바꿔 올렸습니다.

## 파일

| 파일 | 크기 | 조인트 | 애니메이션 |
|---|---|---|---|
| ObsidianDemon_rigged.glb | 4.31 MB | 24 (날개 본 포함) | Idle 2.00s · Walk 1.07s · Attack 1.33s · Roar 1.60s |
| CrystalDemon_rigged.glb | 4.74 MB | 24 (날개 본 포함) | 위와 동일 |
| IceWarrior_rigged.glb | 4.92 MB | 20 | 위와 동일 |
| ArmoredBearWarrior_rigged.glb | 4.56 MB | 20 | 위와 동일 |
| SteampunkDivingSuit_rigged.glb | 4.39 MB | 20 | 위와 동일 |
| **ArmoredAngel_rigged.glb** | **5.28 MB** | **24 (날개 본 + 날개짓)** | Idle 2.03s · Walk 1.10s · Attack 1.33s · Roar 1.60s |
| **ArmoredKnightIncense_rigged.glb** | **4.90 MB** | **20** | Idle 2.03s · Walk 1.10s · Attack 1.33s · Roar 1.60s |
| **CrystalKnight_rigged.glb** | **3.95 MB** | **20** | Idle 2.03s · Walk 1.10s · Attack 1.33s · Roar 1.60s |
| **CyberSamurai_rigged.glb** | **3.98 MB** | **20** | Idle 2.03s · Walk 1.10s · Attack 1.33s · Roar 1.60s |
| **DemonKnightSword_rigged.glb** | **4.46 MB** | **20** | Idle 2.03s · Walk 1.10s · Attack 1.33s · Roar 1.60s |
| **Knight_rigged.glb** | **3.68 MB** | **20** | Idle 2.03s · Walk 1.10s · Attack 1.33s · Roar 1.60s |
| **NineTailedFoxSamurai_rigged.glb** | **5.08 MB** | **38 (꼬리 본 18개 추가)** | Idle 2.03s · Walk 1.10s · Attack 1.33s · Roar 1.60s |

- 텍스처·머티리얼은 원본 그대로 유지(이미지 2장 포함).
- 스킨된 메시 노드가 씬 루트라 Khronos glTF Validator 경고 없음(구조 검사: skin 1개, 애니메이션 채널 4개 모두 유효).
- 신규 7종은 **내보낸 glb를 다시 불러와** 스킨·애니메이션을 재생해 검수했습니다(아래 `previews/`). 1차 5종은 three.js glTF Viewer r176에서도 로드·재생을 확인했습니다.

## 뼈대 이름

기본: `root, hips, spine, chest, neck, head,
shoulder.L/R, upper_arm.L/R, forearm.L/R, hand.L/R,
thigh.L/R, shin.L/R, foot.L/R`

추가 본:
- `ArmoredAngel`, `ObsidianDemon`, `CrystalDemon` — `wing_base.L/R, wing_mid.L/R` (날개)
- `NineTailedFoxSamurai` — `tail_up1~3, tail_mid1~3, tail_low1~3` × L/R (꼬리 9갈래를 3줄기 × 3마디로)

## 애니메이션

- `Idle` — 호흡·미세한 흔들림. 팔은 T/A 자세에서 자연스럽게 내린 자세로 시작하고, 날개는 펄럭임, 꼬리는 좌우로 흔들림.
- `Walk` — 제자리 걷기 루프(뿌리 이동 없음). 골반 좌우 회전 + 어깨 반대 회전, 날개·꼬리 2배 주기 흔들림.
- `Attack` — 오른팔을 뒤로 감았다가 앞으로 내지르는 3단 스윙 + 상체 회전.
- `Roar` — 상체를 젖히고 양팔·날개를 펴는 포효.

## 신규 7종에서 따로 처리한 것

- **팔 내리기**: 원본이 T/A 포즈다 보니, 네 애니메이션 모두 시작 자세에서 팔을 48~62° 내립니다
  (`arms_down`, 모델별 값은 `rig/spec2_*.json`). 손목은 그만큼 반대로 돌려서, 손에 붙은 무기가
  원래 방향(수직·수평)을 유지하게 했습니다.
- **부속품 분리**: 부위 박스(`regions`)로 다음을 지정한 뼈에 고정하거나 가까운 뼈에만 물렸습니다.
  - ArmoredAngel: 날개(등 뒤 y>0.04) → `wing_base/mid`, 후광 상단 → `head`, 긴 드레스 → `hips/spine`
  - ArmoredKnightIncense: 등 뒤 향로 아치 → `chest`, 향로가 달린 치마 → `hips/spine`
  - CrystalKnight: 양어깨 수정 덩어리 → `chest` (팔을 내려도 수정이 따라 휘지 않음)
  - DemonKnightSword / Knight: 망토 → `spine/hips` (한 장으로 유지, 다리 사이에서 찢어지지 않음)
  - CyberSamurai / NineTailedFoxSamurai: 긴 로브·하오리 → `hips/spine`
  - NineTailedFoxSamurai: 등 뒤 꼬리 구역은 다리·팔 뼈의 영향을 배제하고 꼬리 뼈에만 물림(골반 쪽 뿌리는 `spine` 고정)
- **무기**: 원본에서 손 옆에 떠 있는 별도 조각(도끼창·검·향로·카타나·대도)을 `hand.L` 에 100% 가중.
- 메시가 수천 조각으로 흩어진 AI 생성 메시라 Blender 자동 웨이트(heat) 대신
  거리 기반 웨이트(본별 최대 4개 영향)로 스키닝했습니다.
- 손가락은 개별 뼈 없이 `hand` 한 개로 묶였습니다(손톱·발톱 형태).

## 어깨 늘어남 수정 (2026-12-07)

증상: 팔을 크게 들 때(`Roar` 최대 각도, `Attack` 스윙) 어깨·상박 메쉬가 수평으로 길게 늘어난 리본처럼 보임.

원인 두 가지입니다.

1. **갑주 판이 두 뼈에 걸쳐 있었다** — AI 생성 메시는 수천 개의 낱개 판인데, 한 판의 위쪽은 `chest`,
   아래쪽은 `upper_arm` 식으로 정점마다 다른 뼈에 물려 있어 팔이 돌면 판이 두 방향으로 끌려가 찢어졌습니다.
2. **게이트 경계가 판을 가로질렀다** — `arm_y_cut`/`arm_z_max` 박스와 `regions` 박스가 판의 일부만
   덮어, 같은 판 안에서 뼈 배정이 갈렸습니다(특히 어깨 위쪽 z 경계).

수정 내용(`rig/build2.py`, `rig/build.py` 공통):

- **부품 단위 판정**: 메시를 연결 요소(판)로 나눠 게이트·박스 판정을 **판 전체 한 번**으로 처리.
  반쯤 걸친 판이 생기지 않습니다.
- **웨이트 스무딩**: 뼈 경계에서 거리 웨이트가 급변하지 않도록 표면을 따라 10회 평균(α=0.6),
  박스 적용 뒤 4회 추가.
- **판은 한 뼈에 100%**: 크기가 작은 판(대각 0.42 이하)은 판 중심에서 가장 가까운 뼈 하나에 통째로 묶어,
  늘어남도 벌어짐도 없이 갑주처럼 움직입니다. 큰 천(망토·로브·날개)·몸통만 부드러운 블렌딩을 유지합니다.
- **망토 박스에 팔 제외 거리**(`far_from`, 0.10): DemonKnightSword의 망토 박스가 어깨 판까지 잡아당기던 것 수정.
- **Roar 팔 각도 완화**(`roar_arms`, 모델별 20~30°): 갑주가 감당할 수 있는 범위로 포효 자세를 낮췄습니다.

검수(모든 애니메이션·모든 모델, 변 길이 늘어남 비율 = 포즈 시 길이 / 바인드 길이):

| 모델 | 1.8배 초과 엣지 비율 (수정 전 → 후) | 최대 늘어남 (수정 전 → 후, Roar) |
|---|---|---|
| DemonKnightSword | 0.92% → 0.00% | 40.4배 → 1.0배 |
| Knight | 1.04% → 0.00% | 29.6배 → 1.5배 |
| CyberSamurai | 0.77% → 0.00% | 20.9배 → 1.1배 |
| CrystalKnight | 0.54% → 0.00% | 36.7배 → 1.0배 |
| ArmoredKnightIncense | 0.71% → 0.01% | 20.8배 → 2.2배 |
| NineTailedFoxSamurai | 0.31% → 0.05% | 15.6배 → 4.9배 |
| ArmoredAngel | 0.99% → 0.03% | 41.3배 → 6.0배 |
| ArmoredBearWarrior | 0.44% → 0.00% | 93.0배 → 2.0배 |
| IceWarrior | 0.68% → 0.03% | 72.6배 → 4.9배 |
| CrystalDemon | 1.70% → 0.02% | 18.6배 → 8.3배 |
| ObsidianDemon | 1.09% → 0.10% | 17.4배 → 7.8배 |
| SteampunkDivingSuit | 0.83% → 0.03% | 7.2배 → 4.5배 |

- `Idle`·`Walk`도 같이 좋아졌습니다(예: DemonKnightSword Walk 2.58% → 0.00%, Idle 1.46% → 0.00%).
  남은 수치는 큰 천 조각의 안쪽 이음매 몇 개로, 0.01~0.1% 수준이라 눈에 띄지 않습니다.
- 계측 스크립트: `rig/stretch_batch.py`(모델·애니메이션별 늘어남 통계),
  `rig/stretch_worst.py`(가장 많이 늘어난 엣지와 그 뼈 가중치), `rig/plate_diag.py`(판별 뼈 배정),
  `rig/weight_paint_render.py`(뼈별 색으로 칠한 웨이트 맵 렌더).

## 방향

캐릭터는 원본 그대로 **glTF +Z** 를 바라봅니다(Blender 기준 -Y). three.js glTF Viewer 기본 시점에서
얼굴이 카메라를 향하는 것이 확인됩니다. 1차 5종도 같은 방향입니다. 게임에서 -Z 정면이 필요하면
로드 시 `rotation.y = Math.PI` 한 줄로 맞출 수 있습니다.

## 검수 이미지

`previews/` — 12종 모두 모델별 6장:
`*_rest.png`(바인드 포즈), `*_idle.png`, `*_walk.png`, `*_attack.png`, `*_roar.png`,
`*_skeleton.png`(몸을 반투명으로 두고 뼈대를 노란 막대로 표시).
1차 5종의 `viewer_*_skeleton.png`, `viewer_steam_walk.png` 는 그대로 남겨 두었습니다.
(1차 5종은 `downloads/rigged/<모델>_rigged_<동작>.png` 이름의 사본도 함께 갱신했습니다.)

## 재현 방법

```
# 신규 7종 (각 모델)
blender -b --python rig/build2.py -- rig/spec2_<모델>.json [debug]
# 1차 5종
blender -b --python rig/build.py -- rig/spec_<모델>.json
python3 rig/verify_glb.py downloads/rigged/<모델>_rigged.glb
blender -b --python rig/preview_render.py -- <파일목록.json> downloads/rigged/previews
```

- 스펙: `rig/spec2_angel.json`, `spec2_incense.json`, `spec2_crystal.json`, `spec2_cyber.json`,
  `spec2_demon.json`, `spec2_knight.json`, `spec2_fox.json` / `rig/spec_bear.json`, `spec_crystal.json`,
  `spec_ice.json`, `spec_obsidian.json`, `spec_steam.json`
- 전부 다시 뽑기: `bash rig/rebuild_all.sh`
- 계측 도구: `rig/grid_render.py`(0.1 간격 좌표 그리드 렌더), `rig/probe.py`, `rig/silhouette.py`, `rig/quick_render.py`(저해상도 확인용)
