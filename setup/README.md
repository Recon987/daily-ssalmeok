# 자동 갱신 워크플로 설치 (한 번만)

GitHub 앱 권한 때문에 이 저장소에 `.github/workflows/` 파일을 자동으로 올릴 수 없습니다.
아래 한 번만 해 주시면 매일 09:00·14:00(한국시간) 자동 갱신과 GitHub Pages 배포가 함께 켜집니다.

## 방법 (휴대폰에서 3~4단계)

1. 아래 파일을 엽니다 → 오른쪽 위 **Copy raw file** 아이콘을 눌러 전체 복사
   👉 [update-workflow.yml](https://github.com/Recon987/daily-ssalmeok/blob/main/setup/update-workflow.yml)

2. 이 주소로 이동 → **Add file → Create new file**
   👉 https://github.com/Recon987/daily-ssalmeok/new/main

3. 파일 이름 칸에 아래를 입력 (슬래시를 치면 폴더가 자동으로 만들어집니다)

   ```
   .github/workflows/update.yml
   ```

4. 본문 칸을 길게 눌러 **붙여넣기** → 아래 **Commit changes**

끝입니다. 커밋되면 워크플로가 바로 한 번 돌면서 Pages 를 켜고 사이트를 배포합니다.
(2~3분 뒤 https://recon987.github.io/daily-ssalmeok/ )

## 무엇을 하는 워크플로인가

- 매일 09:00 / 14:00 KST 에 `scripts/update_data.py` 실행 → `data/daily.json` 갱신
- 바뀐 내용이 있을 때만 자동 커밋
- GitHub Pages 로 배포 (최초 1회는 Pages 사이트도 자동으로 켬)

## 대안

워크플로 파일을 넣지 않고 **Settings → Pages → Source: Deploy from a branch → main / (root)** 로 직접 켜도 사이트는 열립니다.
이 경우 자동 갱신은 GitHub Actions 대신 별도 스케줄러로 돌려야 합니다.
