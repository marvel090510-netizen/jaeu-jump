# RPG 캐릭터 애니메이션 시트 1차 생산물

2026-12-06 · 탑다운 RPG · 정태겸 님 프로젝트

기준 화풍: 3등신 SD(머리:몸 = 1:2), 굵은 검정 외곽선, 2~3단 셀 채색 + 스크래치/때 텍스처, 낮은 채도 군청·적색 + 흰/회색 트림, 순백 배경.


## 1. 파일 구조

| 경로 | 내용 |
|---|---|
| `atlas/*.webp` | **캐릭터별 아틀라스 11장** (128×128 프레임, 투명 배경, 여백 0, 행=동작 열=프레임) |
| `atlas/manifest.json` | 아틀라스별 행 배치·프레임 수·fps (개발에서 바로 읽어 쓰는 데이터) |
| `frames_128/<캐릭터>/<방향>/<동작>/f_XX.png` | 128×128 개별 프레임 PNG 319장 |
| `raw/` | 생성한 시트 원본 PNG(검수 통과본). `_bak_*`는 폐기한 1차 시도 |
| `qc/` | 아틀라스 확대 검수 이미지, 프리뷰, 측정 리포트 |
| `tools/` | 슬라이싱·팔레트 스왑·아틀라스 조립·QC 스크립트 |


## 2. 아틀라스별 프레임 구성


### `hero.webp` — 주인공 (후드 방랑자) · 63프레임 · 768×1920 (6열 × 15행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | down | idle | 4 | 7 | row 0, col 0~3 |
| 1 | down | walk | 6 | 11 | row 1, col 0~5 |
| 2 | down | attack | 4 | 13 | row 2, col 0~3 |
| 3 | down | hit | 2 | 12 | row 3, col 0~1 |
| 4 | down | death | 5 | 9 | row 4, col 0~4 |
| 5 | up | idle | 4 | 7 | row 5, col 0~3 |
| 6 | up | walk | 6 | 11 | row 6, col 0~5 |
| 7 | up | attack | 4 | 13 | row 7, col 0~3 |
| 8 | up | hit | 2 | 12 | row 8, col 0~1 |
| 9 | up | death | 5 | 9 | row 9, col 0~4 |
| 10 | side | idle | 4 | 7 | row 10, col 0~3 |
| 11 | side | walk | 6 | 11 | row 11, col 0~5 |
| 12 | side | attack | 4 | 13 | row 12, col 0~3 |
| 13 | side | hit | 2 | 12 | row 13, col 0~1 |
| 14 | side | death | 5 | 9 | row 14, col 0~4 |

### `k_shield_azure.webp` — 방패 기사 (단테) · 30프레임 · 512×1280 (4열 × 10행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | down | idle | 3 | 7 | row 0, col 0~2 |
| 1 | down | walk | 4 | 11 | row 1, col 0~3 |
| 2 | down | attack | 4 | 13 | row 2, col 0~3 |
| 3 | down | hit | 2 | 12 | row 3, col 0~1 |
| 4 | down | death | 2 | 9 | row 4, col 0~1 |
| 5 | side | idle | 3 | 7 | row 5, col 0~2 |
| 6 | side | walk | 4 | 11 | row 6, col 0~3 |
| 7 | side | attack | 4 | 13 | row 7, col 0~3 |
| 8 | side | hit | 2 | 12 | row 8, col 0~1 |
| 9 | side | death | 2 | 9 | row 9, col 0~1 |

### `k_shield_carmine.webp` — 방패 기사 (단테) · 30프레임 · 512×1280 (4열 × 10행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | down | idle | 3 | 7 | row 0, col 0~2 |
| 1 | down | walk | 4 | 11 | row 1, col 0~3 |
| 2 | down | attack | 4 | 13 | row 2, col 0~3 |
| 3 | down | hit | 2 | 12 | row 3, col 0~1 |
| 4 | down | death | 2 | 9 | row 4, col 0~1 |
| 5 | side | idle | 3 | 7 | row 5, col 0~2 |
| 6 | side | walk | 4 | 11 | row 6, col 0~3 |
| 7 | side | attack | 4 | 13 | row 7, col 0~3 |
| 8 | side | hit | 2 | 12 | row 8, col 0~1 |
| 9 | side | death | 2 | 9 | row 9, col 0~1 |

### `k_spear_carmine.webp` — 창 기사 · 30프레임 · 512×1280 (4열 × 10행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | down | idle | 3 | 7 | row 0, col 0~2 |
| 1 | down | walk | 4 | 11 | row 1, col 0~3 |
| 2 | down | attack | 4 | 13 | row 2, col 0~3 |
| 3 | down | hit | 2 | 12 | row 3, col 0~1 |
| 4 | down | death | 2 | 9 | row 4, col 0~1 |
| 5 | side | idle | 3 | 7 | row 5, col 0~2 |
| 6 | side | walk | 4 | 11 | row 6, col 0~3 |
| 7 | side | attack | 4 | 13 | row 7, col 0~3 |
| 8 | side | hit | 2 | 12 | row 8, col 0~1 |
| 9 | side | death | 2 | 9 | row 9, col 0~1 |

### `k_spear_azure.webp` — 창 기사 · 30프레임 · 512×1280 (4열 × 10행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | down | idle | 3 | 7 | row 0, col 0~2 |
| 1 | down | walk | 4 | 11 | row 1, col 0~3 |
| 2 | down | attack | 4 | 13 | row 2, col 0~3 |
| 3 | down | hit | 2 | 12 | row 3, col 0~1 |
| 4 | down | death | 2 | 9 | row 4, col 0~1 |
| 5 | side | idle | 3 | 7 | row 5, col 0~2 |
| 6 | side | walk | 4 | 11 | row 6, col 0~3 |
| 7 | side | attack | 4 | 13 | row 7, col 0~3 |
| 8 | side | hit | 2 | 12 | row 8, col 0~1 |
| 9 | side | death | 2 | 9 | row 9, col 0~1 |

### `k_sword_carmine.webp` — 쌍검 기사 · 30프레임 · 512×1280 (4열 × 10행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | down | idle | 3 | 7 | row 0, col 0~2 |
| 1 | down | walk | 4 | 11 | row 1, col 0~3 |
| 2 | down | attack | 4 | 13 | row 2, col 0~3 |
| 3 | down | hit | 2 | 12 | row 3, col 0~1 |
| 4 | down | death | 2 | 9 | row 4, col 0~1 |
| 5 | side | idle | 3 | 7 | row 5, col 0~2 |
| 6 | side | walk | 4 | 11 | row 6, col 0~3 |
| 7 | side | attack | 4 | 13 | row 7, col 0~3 |
| 8 | side | hit | 2 | 12 | row 8, col 0~1 |
| 9 | side | death | 2 | 9 | row 9, col 0~1 |

### `k_sword_azure.webp` — 쌍검 기사 · 30프레임 · 512×1280 (4열 × 10행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | down | idle | 3 | 7 | row 0, col 0~2 |
| 1 | down | walk | 4 | 11 | row 1, col 0~3 |
| 2 | down | attack | 4 | 13 | row 2, col 0~3 |
| 3 | down | hit | 2 | 12 | row 3, col 0~1 |
| 4 | down | death | 2 | 9 | row 4, col 0~1 |
| 5 | side | idle | 3 | 7 | row 5, col 0~2 |
| 6 | side | walk | 4 | 11 | row 6, col 0~3 |
| 7 | side | attack | 4 | 13 | row 7, col 0~3 |
| 8 | side | hit | 2 | 12 | row 8, col 0~1 |
| 9 | side | death | 2 | 9 | row 9, col 0~1 |

### `k_bow_azure.webp` — 활 기사 · 30프레임 · 512×1280 (4열 × 10행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | down | idle | 3 | 7 | row 0, col 0~2 |
| 1 | down | walk | 4 | 11 | row 1, col 0~3 |
| 2 | down | attack | 4 | 13 | row 2, col 0~3 |
| 3 | down | hit | 2 | 12 | row 3, col 0~1 |
| 4 | down | death | 2 | 9 | row 4, col 0~1 |
| 5 | side | idle | 3 | 7 | row 5, col 0~2 |
| 6 | side | walk | 4 | 11 | row 6, col 0~3 |
| 7 | side | attack | 4 | 13 | row 7, col 0~3 |
| 8 | side | hit | 2 | 12 | row 8, col 0~1 |
| 9 | side | death | 2 | 9 | row 9, col 0~1 |

### `k_bow_carmine.webp` — 활 기사 · 30프레임 · 512×1280 (4열 × 10행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | down | idle | 3 | 7 | row 0, col 0~2 |
| 1 | down | walk | 4 | 11 | row 1, col 0~3 |
| 2 | down | attack | 4 | 13 | row 2, col 0~3 |
| 3 | down | hit | 2 | 12 | row 3, col 0~1 |
| 4 | down | death | 2 | 9 | row 4, col 0~1 |
| 5 | side | idle | 3 | 7 | row 5, col 0~2 |
| 6 | side | walk | 4 | 11 | row 6, col 0~3 |
| 7 | side | attack | 4 | 13 | row 7, col 0~3 |
| 8 | side | hit | 2 | 12 | row 8, col 0~1 |
| 9 | side | death | 2 | 9 | row 9, col 0~1 |

### `king_azure.webp` — 왕 · 8프레임 · 512×384 (4열 × 3행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | front | idle | 4 | 7 | row 0, col 0~3 |
| 1 | front | greet | 3 | 8 | row 1, col 0~2 |
| 2 | front | special | 1 | 8 | row 2, col 0~0 |

### `king_carmine.webp` — 왕 · 8프레임 · 512×384 (4열 × 3행)

| 행 | 방향 | 동작 | 프레임 수 | fps | 아틀라스 프레임 인덱스(열 0부터) |
|---|---|---|---|---|---|
| 0 | front | idle | 4 | 7 | row 0, col 0~3 |
| 1 | front | greet | 3 | 8 | row 1, col 0~2 |
| 2 | front | special | 1 | 8 | row 2, col 0~0 |

**합계: 319프레임** (주인공 63 + 기사 8종×30 = 240 + 왕 2종×8 = 16)


## 3. 방향 처리
- 주인공 3방향(아래 down / 위 up / 옆 side). 옆은 코드에서 좌우 반전해 4방향을 만든다.
- 기사 2방향(아래·옆). 옆은 좌우 반전.
- 왕은 정면 고정(1방향).
- 8방향 시트는 만들지 않았다(지시서 규칙).

## 4. 두 나라 처리 (기사 8종 · 왕 2종)
- 같은 몸통 프레임 1벌을 생성한 뒤 **팔레트 스왑**(군청 ↔ 적색)으로 반대 나라를 만들었다.
  - 스왑은 HSV에서 색상군(군청 hue 0.593 / 적색 hue 0.988)만 이동하고, 흰 트림·회색 강철·가죽·금색·피부는 건드리지 않는다(`tools/palette.py`).
  - 기존 색 스왑 완료본(`rpg_knight_shield_red_v1.png`, `rpg_knight_spear_blue_v1.png`)과 비교 검수했고 색이 일치한다.
- 문장은 전부 **십자**로 통일했다(왕의 사자 문장도 십자로 교체).

## 5. 검수 결과

- 프레임 수: 11개 아틀라스 전부 지시서 수량과 일치한다(빈 프레임·중복 프레임 없음).
- 프레임 배경: 투명 PNG(흰 배경 제거). 활 곡선 안쪽처럼 그림에 갇힌 배경도 투명 처리했다.
- 스케일: 기립 동작(아이들·걷기·공격·피격) 프레임의 몸통 중심 띠 높이는 중앙값 112px, 99~113px 범위다. 죽음 행은 눕는 자세라 값이 낮게 측정된다(설계상 정상).
- 발바닥 기준선: 모든 프레임을 bottom 122px에 정렬했다.
- 시트 내 캐릭터 흔들림: 프레임별 바운딩박스 높이 중앙값이 전 행 112px로 일치한다.

### 알려진 한계 (그대로 남긴 것)
1. **긴 무기의 프레임 경계 잘림**: 창·활·홀처럼 몸보다 긴 무기는 128px 프레임을 넘어가므로 끝이 프레임 경계에서 잘린다
   (스펙상 무기 길이 0.8~1.0배 + 고정 128px의 구조적 한계). 기존 레퍼런스도 같은 방식으로 잘려 있다.
2. **방패 기사 피격 1프레임**: 방패 왼쪽 끝이 그림 자체에서 직선으로 잘려 있다(재생성 3회 모두 같은 결과).
3. **왕 special 1프레임**: 홀을 세워 든 자세라 전체 키가 아이들보다 조금 작게 잡힌다(홀 끝까지 프레임에 넣기 위한 조정).
4. **쌍검 기사 검날 색**: 적색 기사는 붉은 검날, 군청 기사는 군청 검날이 된다(팔레트 스왑 규칙 그대로).

## 6. 사용 메모
- `manifest.json`의 `layout`에서 행 번호·프레임 수·fps를 그대로 읽으면 된다.
- 루프 동작(idle·walk)은 마지막 프레임 다음에 첫 프레임이 이어지도록 그렸다.
- 피벗은 **프레임 하단 중앙(x=64, y=122)** 이다.

## 7. 재생성·교체 이력 (2차 수정)
| 대상 | 문제 | 조치 |
|---|---|---|
| king_azure / king_carmine `special` 행 | 홀을 머리 위로 든 자세라 128px에 안 들어가 몸이 작아지고 홀이 잘림 | 홀을 세워 짚고 손바닥을 내미는 자세로 1프레임 재생성(v3), 두 왕 모두 같은 프레임 사용 |
| king `greet` 행 | (1차 확인 결과 정상) | 아틀라스에서 직접 잘라 재확인, 교체 없음 |
| k_shield_* `down attack` 3번째 프레임 | 검과 손이 떨어져 검만 공중에 뜸 | 시트 전체 재생성 → 두 손으로 검을 쥔 자세 |
| k_bow_* `down/side attack` 3번째 프레임 | 활시위·화살 조각이 떠 있고 손이 빔 | 시트 전체 재생성(활을 몸 앞 낮게 드는 자세) |
| k_bow_* 공격 행 전체 | 활 곡선 안쪽 흰 배경이 지워지지 않아 흰 천처럼 보임 | 슬라이싱 단계에서 '그림에 갇힌 페이지 흰색'을 투명 처리 |
| k_spear_* `side attack` 3번째 프레임 | 크라우치 자세가 다른 프레임보다 30% 작게 그려짐 | 몸통 높이 기준 1.3배 스케일 보정(그리기 없이 좌표만) |

## 8. QC 이미지
- `qc/sheet_<캐릭터>.png` — 아틀라스 원본을 회색 배경에 얹어 2배로 확대한 검수본(아틀라스에서 직접 잘라 만든 것)
- `qc/hero_zoom_3x.png` — 주인공 5프레임 3배 확대(128px에서 뭉개지지 않는지 확인용)
- `qc/qc_report.json` — 프레임별 높이·머리폭·몸통높이 측정값
- `downloads/rpg_preview_atlas.png` — 11개 아틀라스 전체 프리뷰
