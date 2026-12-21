# tmart-instagram

티마트 인스타그램(@t_mart_store) 자동 업로드 저장소입니다.

## 사용 방법
1. Claude 채팅에 편집한 사진 + 간단한 내용을 보냅니다.
2. Claude가 캡션을 쓰고, 대표님이 확인합니다.
3. Claude가 `posts/날짜-제목/` 폴더에 사진과 `caption.txt`를 올립니다.
4. GitHub Actions가 자동으로 인스타그램에 게시합니다.

## 폴더 규칙
```
posts/2026-12-21-신상품/
  1.jpg   ← JPEG, 8MB 이하, 1:1 권장 (여러 장이면 파일 이름 순서대로 캐러셀)
  2.jpg
  caption.txt
```
이미 올린 폴더는 `posted.json`에 기록되어 다시 올라가지 않습니다.

## 처음 한 번만 설정 (대표님 직접)
GitHub 저장소 → Settings → Secrets and variables → Actions 에 등록:
- `IG_USER_ID` : 인스타 비즈니스 계정 ID
- `IG_ACCESS_TOKEN` : Meta에서 발급받은 장기 액세스 토큰

토큰은 채팅에 올리지 말고 여기에만 넣어 주세요.
