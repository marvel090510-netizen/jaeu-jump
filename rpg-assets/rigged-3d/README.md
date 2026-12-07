# 리깅된 3D 모델 5종 (2026-12-07)

원본 `attachments/2026-12-07/*.glb` (정적 메시, skins 0 / animations 0) 를 Blender 4.2.3 헤드리스에서
자동 리깅해 내보낸 파일입니다.

## 파일

| 파일 | 크기 | 조인트 | 애니메이션 |
|---|---|---|---|
| ObsidianDemon_rigged.glb | 4.31 MB | 24 (날개 본 포함) | Idle 2.00s · Walk 1.07s · Attack 1.33s · Roar 1.60s |
| CrystalDemon_rigged.glb | 4.74 MB | 24 (날개 본 포함) | 위와 동일 |
| IceWarrior_rigged.glb | 4.92 MB | 20 | 위와 동일 |
| ArmoredBearWarrior_rigged.glb | 4.56 MB | 20 | 위와 동일 |
| SteampunkDivingSuit_rigged.glb | 4.39 MB | 20 | 위와 동일 |

- 텍스처·머티리얼은 원본 그대로 유지(이미지 2장 포함).
- 스킨된 메시 노드가 씬 루트라 Khronos glTF Validator 경고 없음.
- three.js(glTF Viewer r176)에서 로드·스켈레톤 표시·애니메이션 재생 확인.

## 뼈대 이름

`root, hips, spine, chest, neck, head,
shoulder.L/R, upper_arm.L/R, forearm.L/R, hand.L/R,
thigh.L/R, shin.L/R, foot.L/R, toe.L/R`
(+ 날개가 있는 모델: `wing_base.L/R, wing_mid.L/R`)

캐릭터는 glTF 표준대로 -Z 를 바라봅니다.

## 애니메이션

- `Idle` — 호흡·미세한 흔들림, 날개 모델은 날개 펄럭임 포함
- `Walk` — 제자리 걷기 루프(뿌리 이동 없음, 발은 대체로 지면 근처)
- `Attack` — 오른팔 휘두르기 + 상체 회전
- `Roar` — 상체 젖히고 팔·날개 펴기

## 참고

- 메시가 여러 조각으로 나뉜 AI 생성 메시라 Blender 자동 웨이트(heat) 대신
  거리 기반 웨이트(본별 최대 4개 영향)로 스키닝했습니다.
- 손가락은 개별 뼈가 아니라 `hand` 한 개로 묶였습니다(손톱·발톱 형태라 개별 관절이 없음).
- 들고 있는 무기(검·도끼·망치·작살)는 원본에서 손 옆에 떠 있는 별도 조각이라
  `hand.L` 에 100% 가중해 손을 따라 움직이게 했습니다.
- 망토·치마형 장식은 가까운 다리/골반 뼈를 따라갑니다.

## 검수 이미지

`previews/` — three.js 뷰어에서 스켈레톤을 켠 캡처 5장과 Walk 재생 캡처 1장,
그 외 각 모델의 Blender 포즈 렌더(`*_rest.png`, `*_walk.png`, `*_attack.png`, `*_idle.png`).
