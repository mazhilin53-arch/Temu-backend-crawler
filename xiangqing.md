这是接口信息：
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$session.UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
$session.Cookies.Add((New-Object System.Net.Cookie("api_uid", "CiFl6mpi3YQE+Sinst88Ag==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_bee", "igDRLQjkJ8OXOweFlot5gWWnbaECvaps", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("njrpl", "igDRLQjkJ8OXOweFlot5gWWnbaECvaps", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("dilx", "0GAx2obaeMskZBE_BtSpO", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("hfsc", "L3yCfIE27T/7157Ieg==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_nano_fp", "GWZobmioZ3ijh_ZjV8i8g#QWc8e2OQtvvo0DPbWUZzu", "/", "agentseller.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("mallid", "634418217808961", "/", "agentseller.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("sessionType", "0", "/", "agentseller.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("seller_temp", "N_eyJ0IjoiNW9JcDMzS2QrSDhuQVpEZVVOZUVHdEZWTkFyU3hwSVFSNmk2c1RIV3BpeDQyTm1YM3pyMTM0eS9YbENmRXZraWREV1U1V2oyc0ZDb0xVN3dsczJYbHc9PSIsInYiOjEsInMiOjEwMDAxLCJ1IjozMzI4NzU0MDU3MjY4OX0=", "/", "agentseller.temu.com")))
Invoke-WebRequest -UseBasicParsing -Uri "https://agentseller.temu.com/visage-agent-seller/product/skc/pageQuery" `
-Method "POST" `
-WebSession $session `
-Headers @{
"authority"="agentseller.temu.com"
  "method"="POST"
  "path"="/visage-agent-seller/product/skc/pageQuery"
  "scheme"="https"
  "accept"="*/*"
  "accept-encoding"="gzip, deflate, br, zstd"
  "accept-language"="zh-CN,zh;q=0.9"
  "anti-content"="0aqAfa5e-wCEsax3V66flEF8ydEJM0XEubgKBuo6-4AYk9tK9NxGoG_scSef_dsavDLRSMK17UFakU3lkFsAZzKckvLxW-3RcM3R_MsR5-ea_dXDFeHIaokR0HbQlTX5doH0ExXGgoOpdynCwauTJXCjN5ToHo9Z9Pk64lx6yx3UvZezvMPdf6h-yRv-elp1BR1eL4CgeLeF3fW71qCsLfCkt2MEtY9s09qHvkSX0Qwv69HtXVf0dinNHbHYpmynOmqnFQTNQEPNW7wdm5fqg3vmginqHr7v60ltXIQpudJn9dk9PPtoEFKZdzed4YnjcrVdWFfceM3dmkezwMadvFVsKUzLm12bmUz1dDRC_vFeWUBGCsfbkswvkduK4ZAEP9JI2fG_qG92s9cXq-af0X8DbBgmLeD5FFcTkeaet4IuM2-7MBfVEv5c1JO_KuO5QXhB-ipcX999X7T5Emvtv5C8"
  "cache-control"="max-age=0"
  "mallid"="634418217808961"
  "origin"="https://agentseller.temu.com"
  "priority"="u=1, i"
  "referer"="https://agentseller.temu.com/goods/list"
  "sec-ch-ua"="`"Not;A=Brand`";v=`"8`", `"Chromium`";v=`"150`", `"Google Chrome`";v=`"150`""
  "sec-ch-ua-mobile"="?0"
  "sec-ch-ua-platform"="`"Windows`""
  "sec-fetch-dest"="empty"
  "sec-fetch-mode"="cors"
  "sec-fetch-site"="same-origin"
} `
-ContentType "application/json" `
-Body "{`"page`":1,`"pageSize`":20,`"skcTopStatus`":100}"



我需要这些数据：
标题：productName

spu命名中我设定的产品名：设置以后可以同步到这边展示

spuid：productId

每一个spuid对应的skuid：productSkuSummaries中的productSkuId

每一个spuid对应的规格型号：productSkuSummaries中的productSkuSpecList中的specName

每一个spuid对应的货号：productSkuSummaries中的extCode

每一个spuid对应的后台库存：productSkuSummaries中的virtualStock

每一个spuid对应的申报价格：productSkuSummaries中的siteSupplierPrices的supplierPrice，价格有两位小数，比如4919，价格为49.19
