# 밥먹젠 제주 맛집 지도

밥먹젠 블로그(blog.naver.com/hunterz12) 후기를 바탕으로 만든 제주 맛집 지도입니다.

- `index.html`: 지도와 목록 화면
- `data.json`: 맛집 목록 (이름, 동네, 종류, 소개, 조회수, 글 번호)
- `update.py`: 블로그 글 목록에서 조회수를 갱신하고 새 글을 추가
- `.github/workflows/update.yml`: 매일 새벽 `update.py`를 자동 실행

새 글은 `"new": true`, 동네 `제주시`, 종류 `기타`로 임시 추가됩니다. `data.json`에서 동네와 종류를 고치고 `new` 줄을 지우면 정식으로 표시됩니다.
