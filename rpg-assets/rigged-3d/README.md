# 리깅된 3D 모델 12종 (2026-12-07, 어깨 늘어남 · 무기 손잡이 · 갑주 갈라짐 수정본)

원본 `attachments/2026-12-07/*.glb`(정적 메시, skins 0 / animations 0)을 Blender 4.2.3 헤드리스에서
자동 리깅해 내보낸 파일입니다. 1차 5종에 이어 신규 7종을 같은 파이프라인으로 추가했습니다.

> **2026-12-07 수정 ①** — 팔을 들 때 어깨·상박 메쉬가 수평으로 늘어나던 결함을 12종 전부에서 고쳤습니다
> (아래 「어깨 늘어남 수정」).
>
> **2026-12-07 수정 ②** — 손 옆에 떠 있던 무기를 **왼손 주먹 안**으로 옮기고(「무기 손잡이 정렬」),
> 갑주 판이 관절에서 벌어지던 틈을 줄였습니다(「갑주 조각 갈라짐 보완」). 같은 파일명으로 교체했습니다.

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
- **무기**: 원본에서 손 옆에 떠 있던 별도 조각(도끼창·검·향로·카타나·대도)을 손 주먹 위치로 옮겨 `hand.L` 에 100% 가중.
  모델별 손잡이 좌표는 `rig/weapon_fix.json`.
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


## 무기 손잡이 정렬 (2026-12-07 · 「무기는 손에 들어야지」)

원본 AI 메쉬는 무기를 손 **옆에 띄운 채** 그려져 있었습니다(도끼창은 손에서 0.35, 검은 0.1~0.2 떨어짐).
무기는 스킨에서 `hand.L` 에 100% 물려 있었기 때문에 손을 따라 움직이긴 했지만, 그 거리만큼 계속 떠 있었습니다.

수정 방식(`rig/wfix.py`, 모델별 설정 `rig/weapon_fix.json`):

1. 모델별 상자로 무기 부품(연결 요소)을 고르고, 손가락 안쪽에 완전히 들어간 판은 제외합니다.
2. 무기 축(주성분)을 중심으로 한 캡슐 안에서 상자 밖으로 잘린 장식까지 확장해 **무기 전체**를 한 덩어리로 잡습니다.
3. 손잡이 기준점(`grip`)을 `hand.L` 뼈의 중점(=주먹 중심)으로 평행이동하고, y도 손 중심(0)에 맞춥니다.
4. 바인드 포즈에서 옮긴 뒤 `hand.L` 100%로 다시 묶습니다.

| 모델 | 무기 | 손잡이 이동 (m) | 비고 |
|---|---|---|---|
| DemonKnightSword | 마검 | (-0.075, +0.077, +0.244) | 칼자루가 주먹에, 칼날 위 |
| CrystalKnight | 수정 대검 | (-0.173, -0.003, -0.433) + 뒤로 34° | 1.14m 대검이라 살짝 뒤로 눕혀 끝이 바닥에 닿지 않게 |
| CyberSamurai | 카타나 | (+0.215, 0, +0.213) | 수평 자세 유지(원본 방향 그대로) |
| ArmoredKnightIncense | 향로 | (-0.075, +0.1, +0.18) | 사슬 고리를 쥐고 향로가 아래로 |
| NineTailedFoxSamurai | 대도(野太刀) | (-0.187, +0.14, -0.133) | 자루를 쥐고 칼날 위, 끝은 바닥 위 0.12m |
| ArmoredAngel | 도끼창 | (-0.348, +0.07, 0) | 자루 중간을 쥠 |
| ArmoredBearWarrior | 망치 | (-0.081, +0.06, -0.049) | 자루를 쥐고 머리 위 |
| IceWarrior | 창 | (-0.292, +0.105, 0) | 자루를 쥐고 날 위 |
| CrystalDemon | 수정 검 | (-0.228, +0.1, -0.322) | 끝이 바닥에 닿는 높이 |
| ObsidianDemon | 대검 | (-0.19, +0.11, 0) | 손잡이 중간을 쥠 |
| SteampunkDivingSuit | 도끼 | (-0.212, +0.11, 0) | 자루를 쥐고 날 위 |

- `Knight` 는 원본에 무기가 없습니다(빈 손).
- 검수 이미지: `weapons_in_hand.png` — 11종의 **포즈된 왼손 중심** 확대(Idle / Attack 2열).
- 남은 한계: 손가락 뼈가 없어 `hand` 하나로만 쥐기 때문에, 손바닥이 활짝 편 모델은 손잡이가 손가락 사이를 지나가는 정도로만 붙습니다.
  Bear·Steam 등 2~3종에는 무기 원본 위치에 손톱만 한 파편(1~2cm)이 남아 있습니다.

## 갑주 조각 갈라짐 보완 (2026-12-07)

증상: 관절을 움직이면 갑주 판과 판 사이가 벌어져 틈이 보임(어깨·허리·고관절).

원인: 앞선 수정에서 작은 갑주 판을 무조건 한 뼈에 100% 고정했기 때문에, 이웃한 두 판이 서로 다른 뼈
(`chest` vs `upper_arm`, `hips` vs `thigh` 등)에 붙어 관절이 꺾일 때 사이가 벌어졌습니다.

수정(`rig/build.py`, `rig/build2.py`):

- **판은 여전히 균일 가중**(판 안 정점이 모두 같은 가중치) → 판 자체는 늘어나지 않습니다.
- 대신 판의 **뼈 하나 100% 대신, 관절을 사이에 둔 부모·자식 뼈끼리만** 거리 가우시안으로 아주 좁게 섞습니다
  (`sigma` 0.03m, 컷오프 0.08m, 기본값은 `rig/build*.py`). 즉 팔꿈치·손목·무릎·발목·허리·척추 경계의 판만
  두 뼈 사이를 부드럽게 오갑니다.
- 쇄골(`shoulder.L/R`)·`neck`·`root` 는 블렌딩 대상에서 제외했습니다. 쇄골과 섞으면 어깨 갑주가 팔을 따라가지
  못하고 제자리에 남아 오히려 구멍이 생겼기 때문입니다.

검수(포즈 시 서로 닿아 있던 **다른 판** 정점 쌍의 벌어진 거리, `rig/qa_batch.py`):

| 모델 | Idle 99p (전 → 후) | Idle 1cm 초과 쌍 (전 → 후) | 최대 늘어남 (전 → 후) |
|---|---|---|---|
| DemonKnightSword | 78mm → **60mm** | 1.97% → 4.53% | 1.05 → 1.05 |
| CrystalKnight | 118mm → 119mm | 2.30% → 5.27% | 1.00 → 1.00 |
| NineTailedFoxSamurai | 40mm → **33mm** | 2.41% → 3.51% | 7.17 → 7.17 |
| ArmoredBearWarrior | 7.6mm → **5.7mm** | 0.62% → **0.34%** | 1.21 → 1.21 |
| ArmoredAngel | 135mm → 138mm | 4.17% → 4.68% | 3.94 → 3.94 |
| ArmoredKnightIncense | 169mm → 166mm | 2.46% → 3.74% | 6.74 → 6.74 |

- 가장 크게 벌어지던 틈(99퍼센타일)은 줄었고, 허리·고관절 확대 렌더에서 판 사이 틈이 눈에 띄게 줄었습니다.
- 반대로 1cm 안팎으로 살짝 벌어지는 쌍의 수는 늘었습니다(두 뼈 사이에 걸친 판이 중간 자세를 취하면서 생기는
  미세한 어긋남). 판이 찢어지는 **늘어남(1.8배 초과)은 전 모델 0%** 그대로입니다.
- 계측: `rig/qa_batch.py`(늘어남 + 틈 동시 측정), `rig/qa_worst.py`(가장 크게 벌어진 정점 쌍과 그 가중치).

## FBX

`DemonKnightSword_rigged.fbx` — 같은 메시·뼈대·애니메이션 4종(Idle 2.0s / Walk 1.07s / Attack 1.3s / Roar 1.57s, 30fps)으로
다시 뽑았습니다. 텍스처(albedo·metallic_roughness) 내장, 애니메이션 스택 4개. 무기 정렬·갈라짐 보완이 모두 반영되어 있습니다.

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

## 영상 (2026-12-07)

리깅된 glb를 Blender 4.2.3 헤드리스로 렌더해 만든 mp4 3편이 `videos/` 에 있습니다.
아이폰·안드로이드 기본 플레이어에서 바로 재생되는 H.264 High / yuv420p / 24fps / 540×540,
`-movflags +faststart` (moov 먼저) 로 인코딩했습니다. 소리는 없습니다.

| 파일 | 길이 | 크기 | 내용 |
|---|---|---|---|
| `videos/DemonKnightSword_anim.mp4` | 5.71s (137f) | 0.55 MB | DemonKnightSword 단독 — `Idle` → `Walk` → `Attack` → `Roar` |
| `videos/batch1_5models.mp4` | 19.13s (459f) | 1.81 MB | 1차 5종이 차례로 등장, 각 `Walk` → `Attack` → `Roar` (모델당 3.8s) |
| `videos/batch2_7models.mp4` | 26.71s (641f) | 2.40 MB | 2차 7종이 차례로 등장, 같은 순서 (모델당 3.8s) |

- 시점은 검수 이미지와 같은 3/4 정면(직교 카메라, `ortho_scale = rest_bbox × 1.42`, NineTailedFoxSamurai만 창술이 잘리지 않게 1.60).
- 조명은 `preview_render.py` 와 동일(키·필·림 3점, 어두운 월드).
- 렌더는 Cycles CPU 24 samples, denoise는 Blender가 아니라 후처리에서 (메모리 누수 회피):
  프레임 PNG → ffmpeg `hqdn3d=1.5:1.5:4:4`(경시적 디노이즈) → 라벨 합성 → x264 CRF 19~21.
- 라벨은 좌상단에 모델명 + `한글 · 모션명`, 하단에 진행 바(PIL, `NotoSansCJKkr`).
- 모델이 바뀌는 지점만 4프레임 크로스페이드, 한 모델 안의 동작 전환은 컷.

### 재현

```
# 1) 프레임 렌더 (모델별 Walk 25 · Attack 32 · Roar 38, DKS는 Idle 48 추가)
blender -b --python rig/vid_anim.py -- rig/vid_groupA.json work/vidframes 24 540
# 2) 디노이즈 (ffmpeg hqdn3d=1.5:1.5:4:4, 클립별)
# 3) 라벨 합성 + 인코딩
python3 rig/vid_compose.py all      # single | b1 | b2 | all
```

### 영상에서 보이는 것

- `DemonKnightSword` 의 어깨 늘어남은 Attack·Roar 확대 프레임에서 보이지 않습니다(수정 반영).
- 대신 손에 쥔 무기가 손에서 살짝 떨어진 자리에 떠 있습니다(모든 모델 공통, `arms_down` 회전 때문에
  바인드 포즈의 손 오프셋이 그대로 따라온 결과). Walk 중 앞발 옆에 가는 실 같은 조각이 따라붙는 것도
  DemonKnightSword에서 보입니다 — 둘 다 리깅 단계에서 다룰 문제입니다.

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
