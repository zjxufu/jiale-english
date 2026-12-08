# 简报 · 安卓 APK + 离线包（v1.1.0）

更新：2026-12-08 12:4x（本会话）。仓库 `zjxufu/jiale-english`。构建全部在本机 Kylin aarch64 免 Gradle 手工链完成。

## 一、APK 产物（已生成，非计划）
- 文件：`/home/huarun/tools/jle-apk/out/家乐英语-v1.1.0.apk`
- 字节：**28,526,830 B（约 27.2 MB）**
- sha256：`a486c2254b12c6257e6b15e7a974cd19e04576744433f1ce1552c671f6274173`
- 包名 `com.jiale.english`，versionCode 1 / versionName 1.1.0，minSdk 21 / targetSdk 34
- 签名（apksigner verify -v 实测）：**v1(JAR)=true、v2=true、v3=true**，signer=1，证书 DN `CN=Jiale English…`
- 内含：`classes.dex` + `assets/www/{index.html, css/, js/(5), data/(33), img/(1855), manifest.webmanifest, sw.js, audio-test.html}`，共 1905 个条目；**不含 audio/**（183M/11,453 件走离线包，见下）
- keystore/口令：运行时随机生成，仅落 `/home/huarun/tools/jle-apk/out/release.{jks,pass}`（600），**绝不进仓/对话/日志**

### APK 顶层清单（`unzip -l` 实测）
```
AndroidManifest.xml
classes.dex
resources.arsc
res/mipmap/ic_launcher.png
assets/www/{index.html, sw.js, manifest.webmanifest, audio-test.html, css/, js/, data/, img/}
META-INF/MANIFEST.MF  META-INF/JIALE.SF  META-INF/JIALE.RSA   # v1 JAR 签名三件套
```

### 四件工具可用性证据（须带 `PATH=$JAVA_HOME/bin`，d8/apksigner 是裸调 java 的 shell 包装）
```
$ export JAVA_HOME=/home/huarun/tools/jdk17/zulu17.54.21-ca-jdk17.0.13-linux_aarch64; export PATH=$JAVA_HOME/bin:$PATH
d8 --version        → D8 8.2.2-dev (build facedf41bbd28b563d1e9e09c5f72d7c5ca598d5)
aapt2 version       → Android Asset Packaging Tool (aapt) 2.19-10229193
zipalign            → Zip alignment utility
apksigner version   → 0.9
```
（不 export PATH 时 `build-tools/34.0.0/d8` 报 `exec: java：未找到`——正是此因；build_apk.sh 已 export，故打包成功。）

## 二、离线音频包（已生成）
`tools/build_offline_audio_zips.py` → `/home/huarun/tools/jle-apk/offline-audio/`，7 个 zip（合计 150.0MB→压缩约 143MB），每个 ≤39MB（远低于 GitHub 100MB 单文件线），`manifest.json` 记 sha256/bytes/count：
```
word.zip      5,322,688 B  da8be35956e5  1000 件
example.zip  11,542,597 B  b453a3183d86  1000 件
sentence.zip  9,780,097 B  e1ddf8e41643  1000 件
story-1.zip  40,895,201 B  b3e86f34ee50  3766 件
story-2.zip  26,601,353 B  bac000a3a298  2453 件
phrase.zip   12,515,453 B  3b5bc140694c  2208 件
letter.zip      127,984 B  9184fe6712c8    26 件
```
zip 内保留 `audio/<cat>/<file>` 相对路径，解压即就位；生成确定性（固定序 + 时间戳归零）→ 同输入同 sha。已纳入 `重跑顺序.sh` 第 7 步（数据变了自动重生成，包不陈旧）。

### 关于 `audio/extra`（746 件）——现跑判定：不参与离线，非缺口
- 实测：`find audio/extra -type f | wc -l` = 746；`grep -rl audio/extra data/ js/` = **0 引用**；`git check-ignore audio/extra` 命中（.gitignore 已排除，内容寻址去重暂存，`tools/extra-audio-manifest.json` 740 条 `<sha>.mp3`，status ok）。
- 口径一致：`audioCount=11,453` = word1000+example1000+sentence1000+story6219+phrase2208+letter26，**不含 extra**；refresh_index/reconcile_audio/qc 六类口径均不含 extra。离线包 CATS 与之完全对齐（11,453 条目 == manifest）。
- `js/app.js:78` 的 `kind:'extra'` 只是播放类别名，其 `path` 取自 `x.audio`（指向 audio/word 或 audio/phrase，**均在离线包内**），故 App 装完 + 离线包下完后，六类发音全离线可播；audio/extra 目录本身是无数据引用的历史暂存，正确排除。
- 结论：选 **②不参与离线**（并已在脚本注释与本简报写明）；extra 目录若日后要启用需先补数据引用再入 CATS。

## 三、构建链（可复现，脚本 `tools/build_apk.sh`）
1. JDK：Zulu 17.0.13 aarch64（Adoptium 仅 ~56KB/s 弃用，Zulu ~26MB/s）→ `/home/huarun/tools/jdk17/`
2. Android：cmdline-tools + `sdkmanager` 装 `platforms;android-34` + `build-tools;34.0.0` → `/home/huarun/tools/android/`
   - 实测本机 aarch64 可直接跑 build-tools 的 `aapt2`/`zipalign`（Google 已发 arm64 linux 主机件）；`d8`/`apksigner` 走 java
3. 打包：`aapt2 compile --dir res →(unzip)→ .flat` → `aapt2 link -A assets --java gen` → `javac`(android.jar) → `d8` 出 `classes.dex` → `zip` 塞入 → `zipalign -f 4` → `apksigner sign`

## 四、file:// 两坑（已防）
- **SW 不注册**：web 代码 `js/app.js` boot 里本就是 `if (!Data.State.isFile && 'serviceWorker' in navigator)`，file:// 下 `isFile=true` 不注册 → 不会首屏抛错白屏（实测 APK 已按此构建）。
- **localStorage / fetch 分片**：`MainActivity` 开 `setDomStorageEnabled(true)`+`setAllowFileAccess(true)`+`setAllowContentAccess(true)`+`setAllowFileAccessFromFileURLs(true)`+`setAllowUniversalAccessFromFileURLs(true)`，收藏/进度(bse-fav) 与 data 分片 fetch 才在 file:// 下可用。

## 五、首屏时间（诚实：APK 侧待真机，不编数）
- 网页版逐请求慢是 Pages 每请求延迟（主控 12:0x 实测：`/` 3.66s、`/js/app.js` 4.70s、`/audio/letter/a.mp3` 1.89s；换 fastly jsDelivr `index.json` 0.667s）。
- APK 把 shell+css+js+data+img 打进 assets/www，首屏从本地 file:// 读，**不再走 232 条 precache 逐请求**，理论首屏应显著快于网页首屏；但**本机无设备/模拟器，无法给出 APK 首屏真实毫秒数**——须平板安装后实测（见下自证方法）。不拿估计冒充实测。

## 六、安装自证步骤（交用户真机）
1. 平板允许「未知来源」安装（HeyTap：设置→隐私→未知来源，或安装时允许）。
2. 传 `家乐英语-v1.1.0.apk` 安装；打开应直接进首页（本地资源，无网络也应能看词/句/故事/字母文本与图）。
3. 自证：进单词页点🔊（走网络取 mp3 或离线包）、字母页看笔顺动画、收藏一个词→退出重进→收藏仍在（验 file:// localStorage）。
4. 首屏计时：从点图标到首页可交互的秒表数，与网页版对比。

## 七、明确未完成（不粉饰）
- **App 内「一键下载离线音频」下载器未接入**：zip 包 + 生成脚本 + sha manifest 已就绪，但 WebView JS 侧的下载/解压/断点续传/进度/校验 UI 尚未写（需 JS 接口 + Android 下载与解压落地）。当前 APK 音频走网络（Pages/jsDelivr），离线音频为「已备好包、待接下载器」。
- **jsDelivr 优先兜底**（改善网页版）：思路已验证（0.667s vs 3.66s），SW 双源加载逻辑未实现，列为后续。
- APK 首屏真实毫秒数：待真机。

## 八、取数命令（复制即刷）
```bash
APK=/home/huarun/tools/jle-apk/out/家乐英语-v1.1.0.apk
stat -c %s "$APK"; sha256sum "$APK"
export JAVA_HOME=/home/huarun/tools/jdk17/zulu17.54.21-ca-jdk17.0.13-linux_aarch64
java -jar /home/huarun/tools/android/build-tools/34.0.0/lib/apksigner.jar verify -v "$APK" | head
python3 -c "import json;print(json.load(open('/home/huarun/tools/jle-apk/offline-audio/manifest.json'))['zips'])"
```
