# 납기 지연을 줄이면 모든 주문이 좋아질까?

한 설비의 주문 순서를 바꾸기 전에 기존 순서, 추천 순서와 **더 늦어지는 주문**을 함께 보여 주는 로컬 모의 실습입니다. LangGraph가 입력 검증과 검토 분기를, Python 부분집합 동적 계획법이 순서 계산을 담당합니다. 외부 모델 호출과 설비 연결은 없습니다. ChatGPT가 구현하고 로컬에서 테스트한 교육용 데모입니다.

[주문별 결과](evidence/tradeoff.json) · [100건 비교](evidence/cases.csv) · [강의와 고객 검수표](HANDOFF.md)

## 중단 전후에 주문을 나눠 배정하기

[10분 실습과 검수표](docs/downtime.md)에서 5분부터 9분까지 설비가 멈출 때를 다룹니다. 총 지각이 20분에서 9분으로 줄어도 한 주문은 6분 더 늦어집니다. 별도의 분 단위 전수 검사로 216개 작은 조건을 대조했습니다.

`python downtime.py examples/downtime.json` · [불가능한 입력](examples/downtime-hold.json)

## 3분 재현

Python 3.12 기준입니다. 첫 설치 후에는 네트워크나 인증 키가 필요 없습니다.

```bash
git clone --depth 1 --branch portfolio/a-downtime-oracle https://github.com/hskim-solv/production-scheduling-lab.git
cd production-scheduling-lab
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python cli.py examples/tradeoff.json
python -m unittest -v
python compare.py
```

Windows PowerShell에서는 활성화 단계에서 .venv/Scripts/Activate.ps1을 실행합니다. 입력은 [작업명, 작업 시간(분), 기준 시점부터 납기까지의 분]으로 구성한 배열입니다. 작업명은 고유해야 하며 소요 시간은 양의 정수, 납기는 0 이상 정수입니다.

## 왜 추천을 바로 실행하지 않는가

[두 주문 예시](examples/tradeoff.json)에서 X는 4분이 걸리고 납기는 1분, Y는 1분이 걸리고 납기는 2분입니다. 납기를 지킬 수 없는 X도 작업해야 합니다.

|순서|X 지각|Y 지각|총 지각|두 작업 종료|
|---|---:|---:|---:|---:|
|X → Y|3분|3분|6분|5분|
|Y → X|4분|0분|4분|5분|

전체 지각은 2분 줄지만 X는 1분 더 늦습니다. [실행 결과](evidence/tradeoff.json)의 worse_off에 X가 남고 상태는 needs_review입니다. 작업 순서를 확정하거나 공정에 명령을 보내지 않습니다.

## 비교 실험

시드 1219로 각 5개 주문을 가진 가상 작업표 100건을 만들었습니다. 작업 시간은 1~10분, 납기는 3~35분 균등 정수입니다.

|비교 방식|총 지각 시간(작업·분)|
|---|---:|
|입력 순서|2,389|
|빠른 납기순|1,099|
|부분집합 DP|969|

납기순보다 31개 개선, 69개 동률입니다. 총 지각은 11.8% 감소했습니다. 최적해 후보에는 두 비교 순서도 포함되므로 이 조건에서 더 나빠지지 않는 것이 당연합니다. 생산량 향상이나 고객 현장의 비용 절감을 측정하지 않았습니다. [100개 원자료](evidence/cases.csv) · [테스트 기록](evidence/tests.txt) · [실습과 인수 기준](HANDOFF.md)

## 알고리즘과 범위

모든 주문이 시점 0에 가능하며 분할·준비시간·선행 관계가 없습니다. 한 주문의 지각은 max(0, 완료시각−납기)입니다. 부분집합 S의 마지막 작업 i를 고르면 그 완료 시각은 순서에 관계없이 S의 총 작업 시간 P(S)입니다.

```text
D(∅) = 0
D(S) = min over i in S of D(S minus i) + max(0, P(S) - due[i])
```

각 상태에서 원래 입력 인덱스 순서를 함께 저장해 동률을 결정합니다. 부분집합 수는 2^n이며 경로 복사 비용도 발생합니다. 최대 14개로 입력을 제한합니다. [전수 탐색 대조](test_oracle.py)는 크기 1~7의 별도 140건에서 최적값과 동률 순서까지 비교합니다. 14건은 동일한 작업의 경계 사례로만 검사했습니다. 테스트 기록은 로컬 실행 기준입니다.
