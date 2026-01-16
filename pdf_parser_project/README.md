# PDF Parser with Gemini AI

PDF를 파싱하여 Elasticsearch 저장용 마크다운 및 구조화된 데이터를 생성하는 Python 프로그램입니다.

## 주요 기능

### 🎯 핵심 특징
- **페이지 단위 처리**: 각 페이지 번호를 유지하고 결과물에 포함
- **메타데이터 보존**: 텍스트, 폰트, 위치 정보 등을 포함한 구조화된 데이터
- **복잡한 표 처리**: Nested Table을 포함한 복잡한 표를 정확하게 마크다운으로 변환
- **이미지 분석**: Gemini AI를 활용하여 이미지 내용을 상세히 설명
- **Elasticsearch 최적화**: 페이지별/섹션별 JSON 객체 배열 형태로 출력

### 📦 기술 스택
- **언어**: Python 3.8+
- **LLM API**: Google Gemini 2.0 Flash (멀티모달 성능 및 비용 효율성)
- **PDF 라이브러리**:
  - PyMuPDF (fitz): 텍스트 추출, 이미지 추출, 페이지→이미지 변환
  - pdfplumber: 표 감지 및 구조 분석

## 설치 방법

### 1. 저장소 클론 또는 파일 다운로드

```bash
cd pdf_parser_project
```

### 2. 가상 환경 생성 (권장)

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 또는
venv\Scripts\activate  # Windows
```

### 3. 의존성 설치

```bash
pip install -r requirements.txt
```

### 4. 환경 변수 설정

```bash
cp .env.example .env
```

`.env` 파일을 열고 다음 항목을 설정:

```bash
GEMINI_API_KEY=your_actual_api_key_here
```

## 사용 방법

### 기본 사용법

```bash
python main.py input.pdf
```

### 처리 모드 선택

#### 1. Text-First 모드 (기본, 비용 효율적)
```bash
python main.py input.pdf --mode text_first
```

- PyMuPDF로 텍스트 추출
- 간단한 표는 pdfplumber로 변환
- 복잡한 표와 이미지만 Gemini로 분석
- **추천**: 대부분의 경우에 적합

#### 2. Full Vision 모드 (고품질)
```bash
python main.py input.pdf --mode full_vision
```

- 전체 페이지를 이미지로 변환하여 Gemini로 분석
- 레이아웃과 구조를 정확히 파악
- **추천**: 복잡한 레이아웃의 문서

### 추가 옵션

```bash
# 출력 디렉토리 지정
python main.py input.pdf --output ./my_output

# DPI 설정 (이미지 품질)
python main.py input.pdf --dpi 200

# 모든 옵션 조합
python main.py input.pdf --mode full_vision --output ./results --dpi 300
```

## 출력 파일

프로그램 실행 후 다음 파일들이 생성됩니다:

### 1. output.json
Elasticsearch 인덱싱용 JSON 파일

```json
[
  {
    "page_number": 1,
    "document_title": "문서 제목",
    "content": "마크다운 형식의 페이지 내용...",
    "raw_text": "원본 텍스트...",
    "metadata": {
      "has_tables": true,
      "has_images": false,
      "table_count": 2,
      "image_count": 0
    },
    "search_text": "검색 최적화된 텍스트..."
  }
]
```

### 2. output.md
사람이 읽을 수 있는 마크다운 파일

```markdown
# 문서 제목

**Author:** 저자명
**Total Pages:** 10

---

## Page 1

페이지 내용...

| 표 | 내용 |
|---|---|
| 데이터 | 값 |

**[Image 1]**

이미지 설명...

---
```

### 3. es_mapping.json
Elasticsearch 인덱스 매핑 정의

## 설정 옵션

`.env` 파일에서 다양한 설정을 변경할 수 있습니다:

### 처리 모드
```bash
PROCESSING_MODE=text_first  # 또는 full_vision
```

### 표 복잡도 임계값
```bash
TABLE_COMPLEXITY_THRESHOLD=3
```
- 이 값 이상의 복잡도를 가진 표는 Gemini로 처리
- 값이 낮을수록 더 많은 표를 Gemini로 처리 (비용 증가)

### 이미지 품질
```bash
IMAGE_DPI=300  # 기본값: 300
```
- 높은 DPI = 더 나은 품질, 더 큰 파일, 더 느린 처리

### API 요청 제한
```bash
GEMINI_REQUESTS_PER_MINUTE=60
```
- Gemini API 호출 빈도 제한

## 프로젝트 구조

```
pdf_parser_project/
├── main.py                      # 메인 실행 파일
├── config.py                    # 설정 및 환경변수 관리
├── pdf_parser.py               # PDF 파싱 (PyMuPDF + pdfplumber)
├── gemini_analyzer.py          # Gemini API 연동
├── elasticsearch_formatter.py  # Elasticsearch 포맷 변환
├── utils.py                    # 유틸리티 함수
├── requirements.txt            # 의존성
├── .env.example               # 환경변수 예시
└── README.md                   # 이 파일
```

## 작동 원리

### Text-First 모드 (기본)

1. **PDF 로드**: PyMuPDF와 pdfplumber로 PDF 열기
2. **페이지별 처리**:
   - PyMuPDF로 텍스트 블록 추출 (위치 정보 포함)
   - pdfplumber로 표 감지
   - 간단한 표: 자체 마크다운 변환
   - 복잡한 표: Gemini Vision으로 변환
   - 이미지: Gemini로 내용 분석
3. **통합 및 정렬**: 위치 정보를 기반으로 콘텐츠 정렬
4. **출력 생성**: JSON 및 Markdown 파일 생성

### Full Vision 모드

1. **PDF 로드**: PyMuPDF로 PDF 열기
2. **페이지별 처리**:
   - 각 페이지를 고해상도 이미지로 변환
   - Gemini Vision으로 전체 페이지 분석
   - 마크다운 형식으로 변환
3. **출력 생성**: JSON 및 Markdown 파일 생성

## 표 처리 방식

### 간단한 표
- pdfplumber로 감지 및 추출
- 프로그램 내부에서 마크다운으로 변환
- 비용 절감

### 복잡한 표 (Complexity >= 3)
- 다음 조건 중 하나 이상 해당:
  - 표 안에 표 (Nested Table)
  - 불규칙한 열 수 (병합된 셀)
  - 50개 이상의 셀
  - 복잡한 텍스트 구조
- Gemini Vision으로 정확하게 변환

## Elasticsearch 인덱싱

### 자동 인덱싱 (향후 기능)

`.env`에서 Elasticsearch 설정:

```bash
ES_HOST=localhost
ES_PORT=9200
ES_INDEX=pdf_documents
```

### 수동 인덱싱

생성된 `output.json`을 사용하여 직접 인덱싱:

```bash
# Elasticsearch 매핑 생성
curl -X PUT "localhost:9200/pdf_documents" \
  -H 'Content-Type: application/json' \
  -d @output/es_mapping.json

# 문서 인덱싱
curl -X POST "localhost:9200/pdf_documents/_bulk" \
  -H 'Content-Type: application/json' \
  --data-binary @output/output.json
```

## 비용 최적화 팁

### 1. Text-First 모드 사용
- 기본 모드로 대부분의 경우 충분
- Gemini API 호출 최소화

### 2. 표 복잡도 임계값 조정
```bash
TABLE_COMPLEXITY_THRESHOLD=5  # 값을 높이면 비용 절감
```

### 3. DPI 조정
```bash
IMAGE_DPI=200  # 낮은 DPI로 처리 속도 향상, 비용 절감
```

### 4. 배치 처리
- 여러 PDF를 한 번에 처리하면 효율적

## 트러블슈팅

### API Key 오류
```
ValueError: GEMINI_API_KEY is required
```
→ `.env` 파일에 유효한 API 키 설정

### 메모리 부족
- DPI 값을 낮춤: `IMAGE_DPI=150`
- 페이지별로 나눠서 처리

### 표 변환 품질 낮음
- 복잡도 임계값을 낮춤: `TABLE_COMPLEXITY_THRESHOLD=2`
- Full Vision 모드 사용

### 느린 처리 속도
- Text-First 모드 사용
- 요청 제한 증가: `GEMINI_REQUESTS_PER_MINUTE=120`

## 라이선스

MIT License

## 기여

이슈와 PR을 환영합니다!

## 문의

문제가 발생하면 이슈를 등록해주세요.
