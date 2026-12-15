// Google Cloud Vision 辨讀稿的結構性拆解＋標點歸位＋校訂表套用。
// build-chronology-text.mjs 用它產出各頁校訂全文；年表建置只讀校訂全文，不再自己讀辨讀稿。
// 原在 build-chronology.mjs，2026-12-15 抽出，兩支腳本才不會各讀各的底稿。
import { readFileSync, existsSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { widen, dots, cornerQuotes } from './punctuation.mjs'

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..')
const gcvDir = join(root, 'data/materials/chronology/gcv/txt')
const fail = (msg) => { console.error(`✗ ${msg}`); process.exit(1) }

const HEADER_TEXT = '朱家驊先生年譜簡編'
const isCJK = (s) => /[㐀-鿿]/.test(s)
// 版面上不該出現的符號：漢字、CJK 標點、全形符號、基本西文（含帶重音的歐洲人名字母）、
// 少數常見標點與符號之外的字元，一律視為辨讀誤讀（本頁圖確認過原書 1964 年鉛印，
// 不可能出現希臘文送氣符或天城文縮寫號這類符號），逐字元剔除，不猜測正確字形應是什麼。
const STRAY_GLYPH = /[^㐀-鿿　-〿＀-￯ -~À-ſ–—‘’“”…○●〇]/g
const stripStrayGlyphs = (s) => s.replace(STRAY_GLYPH, '')

// opts.plate：半色調照片頁，只有圖說，沒有書眉與頁碼，略過那兩步
export const linesFromGcv = (pdfPage, bookPage, gcvCommonHits = new Map(), opts = {}) => {
  const raw = readFileSync(join(gcvDir, `pg-${String(pdfPage).padStart(2, '0')}.txt`), 'utf8')
  let lines = raw.split('\n').map((l) => l.trim()).filter(Boolean)

  // 書眉「朱家驊先生年譜簡編」多半是首行，但頁面轉角處的雜訊字元有時排在它前面，
  // 只在前五行找，找不到就中止——寧可停下等人看，不猜書眉在哪。
  if (!opts.plate) {
    const headerIdx = lines.slice(0, 5).findIndex((l) => l.replace(/^[·•●○\-\s]+/, '') === HEADER_TEXT)
    if (headerIdx === -1) fail(`pg-${pdfPage}（原書第 ${bookPage} 頁）：前五行找不到書眉「${HEADER_TEXT}」`)
    lines.splice(headerIdx, 1)

    // 頁碼在頁尾，形式不一（-353-、354、·362、- 365 -、394~），但去掉非數字字元後
    // 一定等於原書頁碼；全頁只找一次，找不到或找到兩次都中止。
    const footerIdxs = lines.reduce((acc, l, i) => {
      if (!isCJK(l) && l.replace(/[^0-9]/g, '') === String(bookPage)) acc.push(i)
      return acc
    }, [])
    if (footerIdxs.length !== 1) fail(`pg-${pdfPage}（原書第 ${bookPage} 頁）：頁碼「${bookPage}」命中 ${footerIdxs.length} 次，須剛好 1 次`)
    lines.splice(footerIdxs[0], 1)

  }

  // 版面裝飾線與污點常被讀成孤立的短字元（-、,、·、0、1、Sp、mang）。真正的正文
  // 一定含漢字；不含漢字又在六個字以內的行，一律當雜訊丟棄。
  lines = lines.filter((l) => isCJK(l) || l.length > 6)
  // 首頁書眉下另印作者署名「胡頌平」（辨讀稿偶爾夾一個空格），只出現這一次，不是正文
  lines = lines.filter((l) => !/^胡\s*頌\s*平$/.test(l))
  // 行內偶爾夾雜辨讀引擎誤讀出的孤立符號（希臘文送氣符、天城文縮寫號一類），
  // 這類符號不可能是 1964 年鉛印本身的字，逐字元剔除
  lines = lines.map(stripStrayGlyphs).filter(Boolean)
  // GCV 在直排欄位間插的空格是版面雜訊，原書漢字間不排空格。兩側是漢字或全形符號的
  // 空格收掉；左鄰是緊跟著漢字的半形逗號句號也一併收（「九月, 先生」），收完 widen
  // 才看得到全形鄰居。拉丁詞之間的空格兩側都不是漢字，不動。
  const CJKISH = '[一-鿿㐀-䶿豈-﫿　-〿＀-￯]'
  const SPACE_RUN = new RegExp(`(${CJKISH}[,.]?)[ \\t]+(?=${CJKISH})`, 'g')
  // 彎引號要先轉成「」『』，widen 的鄰居判斷才認得它們是全形
  lines = lines.map((l) => dots(widen(cornerQuotes(l.replace(SPACE_RUN, '$1')))).text)
  const applyCorrections = (file, label, requireHit) => {
    if (!existsSync(file)) return
    for (const row of readFileSync(file, 'utf8').split('\n')) {
      // 正欄留空＝刪去該串（辨讀稿把一欄的字排到頁尾去了，原位另有一條把它接回）。
      // 因此先切欄再看內容，不先 trim——trim 會把行末那個 TAB 一併吃掉，空的正欄
      // 就變成只有一欄的壞格式。
      const t = row.replace(/\r$/, '')
      if (!t.trim() || t.trimStart().startsWith('#')) continue
      const [wrongRaw, rightRaw] = t.split('\t')
      // 誤欄與正欄可用 \n 表示換行，才補得回被辨讀稿丟掉的整行（如「方。」）
      const wrong = wrongRaw?.replaceAll('\\n', '\n')
      const right = rightRaw?.replaceAll('\\n', '\n')
      if (!wrong || right === undefined) fail(`${file}：格式須為「誤 TAB 正」，讀到「${t}」`)
      // 整頁接成一段再比對，誤欄才能跨行（含 \n）；不含 \n 的條目與逐行比對的結果相同
      const joined = lines.join('\n')
      const hits = joined.split(wrong).length - 1
      if (!hits && requireHit) fail(`${label}：校訂表的「${wrong}」在本頁 0 命中`)
      if (hits) {
        lines = joined.replaceAll(wrong, right).split('\n')
        gcvCommonHits.set(wrong, (gcvCommonHits.get(wrong) ?? 0) + hits)
      }
    }
  }
  // 全書性的 GCV 固定誤讀（同一個誤讀散在多頁），一張表套所有 GCV 頁，命中數建置完驗總數
  applyCorrections(join(root, 'data/materials/chronology/corrections/gcv-common.tsv'), 'gcv-common', false)
  // 該頁逐處核過原頁圖的錯字，每條在該頁至少命中一次
  applyCorrections(join(root, 'data/materials/chronology/corrections', `pg-${String(pdfPage).padStart(2, '0')}.tsv`), `pg-${pdfPage}（原書第 ${bookPage} 頁）`, true)
  return lines
}
