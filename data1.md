需要的数据：
目标ROSE：roas_str
推广日预算:budget_str
每笔成交花费（全域）:transaction_cost下的total下的trans_val
总花费:spend下的total下的trans_val






请求网址
https://ads.temu.com/api/v1/coconut/ad/ads_detail
请求方法
POST
状态代码
200 OK
远程地址
198.18.0.53:443
引荐来源网址政策
strict-origin-when-cross-origin
access-control-allow-credentials
true
access-control-allow-origin
https://ads.temu.com
cip
142.249.36.43
content-encoding
gzip
content-security-policy
default-src 'unsafe-inline' 'unsafe-eval' blob: data: *.temu.com *.kwcdn.com; frame-ancestors 'self'; report-uri /api/sec-csp/110001601/enforce
content-security-policy-report-only
default-src 'unsafe-inline' 'unsafe-eval' blob: data: *.temu.com *.kwcdn.com; frame-ancestors 'self'; report-uri /api/sec-csp/110001601/report
content-type
application/json
date
Tue, 28 Jul 2026 08:30:34 GMT
server
Server
strict-transport-security
max-age=31536000
vary
origin
x-gateway-request-id
1785227434703-37801767b8919249acedcd019fa7d8dacf-30
yak-timeinfo
1785227434703|127
:authority
ads.temu.com
:method
POST
:path
/api/v1/coconut/ad/ads_detail
:scheme
https
accept
application/json, text/plain, */*
accept-encoding
gzip, deflate, br, zstd
accept-language
zh-CN,zh;q=0.9
content-length
347
content-type
application/json;charset=UTF-8
cookie
api_uid=CiFl6mpi3YQE+Sinst88Ag==; _bee=igDRLQjkJ8OXOweFlot5gWWnbaECvaps; njrpl=igDRLQjkJ8OXOweFlot5gWWnbaECvaps; dilx=0GAx2obaeMskZBE_BtSpO; hfsc=L3yCfIE27T/7157Ieg==; region=0; _nano_fp=GWZobmioI3ioeji2ZaZv4#n2SN4DVQtvXn49Syj7RuC; ad_timezone=Asia%2FShanghai; img_sup=avif%2Cwebp; auth_token=eyJraWQiOiJ2MSIsImN0eSI6IkpXVCIsImVuYyI6IkEyNTZHQ00iLCJhbGciOiJkaXIifQ..02E7d_LzSwcF4h3I.j15MTG4XctRPZ5aMVBxXRZR8CIsgaNSaJ_tBdw-J0oaa3phyPN2Q3NpY1oXvYrCDXCGU03NeZUumfoR-9O7tSj5sHOSzyRqnz1naIgwMtoX7uZkExt3L1a3S2WMQTZuo4erihaCMM8cw4z16WZ35KIygB2Lvp4KdFI9lhKA5Z07YVhzYFdXOATibOOJclwfGyLNxNYRgt8-iaNd17xU3FPQNynfewQhnDsX6Tb_gBVyU1LwxJ7Vx_rNSerrgIU7zxwxWXpcYDJUIRLARfAPYxkSAhan-2PaDzigL6Pt1Tlqnq0R5UFLTYuWZ3MVq-Q4woJ1UOkcqTg_gRub2CUFrhtPfEGuhCMEsThAqj4rnrjmvMIomIISj6ORJdfP65I-wfrhdXORBASoTSiRZZ8kAmvpj1bI7g42hpQ0Uks_ZjvccGKc1bFU6Hd0NdA6RA6qdZimV-6LKTyU.ol1R4AY8EQ4uDDakJRzwEQ; ad_uin=BzkghgZmL0uP1wtBS7XGUg; ad_site=""; MALL_ID=634418217808961; ad_area=1; ad_language=zh-Hans; mall_ad_timezone=Asia%2FShanghai
origin
https://ads.temu.com
priority
u=1, i
referer
https://ads.temu.com/ad-list.html?_x_source=12&_x_sessn_id=2a7pcltlib&refer_page_name=adList&refer_page_id=22950_1785215143293_yo8t41kpur&refer_page_sn=22950
sec-ch-ua
"Not;A=Brand";v="8", "Chromium";v="150", "Google Chrome";v="150"
sec-ch-ua-mobile
?0
sec-ch-ua-platform
"Windows"
sec-fetch-dest
empty
sec-fetch-mode
cors
sec-fetch-site
same-origin
user-agent
Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36
x-ad-request-id
d254ff16-19a2-49d7-9d1d-8405ed187aa3
x-document-referer
https://ads.temu.com/ad-list.html?_x_source=12&_x_sessn_id=2a7pcltlib&refer_page_name=home&refer_page_id=22941_1785215136644_73yjftp5mx&refer_page_sn=22941&is_back=1
x-phan-data
0aeJxNy8kNgDAQQ1EJKIdD7FlTC6IxykslcCAMx6dvj3VrGOu1HIg00hE9te1TKTBOsZnxa2we_xauWUrxWoLPsWRKfRUqkC4lBXHej0QfdA




$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$session.UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
$session.Cookies.Add((New-Object System.Net.Cookie("api_uid", "CiFl6mpi3YQE+Sinst88Ag==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_bee", "igDRLQjkJ8OXOweFlot5gWWnbaECvaps", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("njrpl", "igDRLQjkJ8OXOweFlot5gWWnbaECvaps", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("dilx", "0GAx2obaeMskZBE_BtSpO", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("hfsc", "L3yCfIE27T/7157Ieg==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("region", "0", "/", "ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_nano_fp", "GWZobmioI3ioeji2ZaZv4#n2SN4DVQtvXn49Syj7RuC", "/", "ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("ad_timezone", "Asia%2FShanghai", "/", "ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("img_sup", "avif%2Cwebp", "/", "ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("auth_token", "eyJraWQiOiJ2MSIsImN0eSI6IkpXVCIsImVuYyI6IkEyNTZHQ00iLCJhbGciOiJkaXIifQ..02E7d_LzSwcF4h3I.j15MTG4XctRPZ5aMVBxXRZR8CIsgaNSaJ_tBdw-J0oaa3phyPN2Q3NpY1oXvYrCDXCGU03NeZUumfoR-9O7tSj5sHOSzyRqnz1naIgwMtoX7uZkExt3L1a3S2WMQTZuo4erihaCMM8cw4z16WZ35KIygB2Lvp4KdFI9lhKA5Z07YVhzYFdXOATibOOJclwfGyLNxNYRgt8-iaNd17xU3FPQNynfewQhnDsX6Tb_gBVyU1LwxJ7Vx_rNSerrgIU7zxwxWXpcYDJUIRLARfAPYxkSAhan-2PaDzigL6Pt1Tlqnq0R5UFLTYuWZ3MVq-Q4woJ1UOkcqTg_gRub2CUFrhtPfEGuhCMEsThAqj4rnrjmvMIomIISj6ORJdfP65I-wfrhdXORBASoTSiRZZ8kAmvpj1bI7g42hpQ0Uks_ZjvccGKc1bFU6Hd0NdA6RA6qdZimV-6LKTyU.ol1R4AY8EQ4uDDakJRzwEQ", "/", ".ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("ad_uin", "BzkghgZmL0uP1wtBS7XGUg", "/", ".ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("ad_site", "`"`"", "/", ".ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("MALL_ID", "634418217808961", "/", ".ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("ad_area", "1", "/", "ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("ad_language", "zh-Hans", "/", ".ads.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("mall_ad_timezone", "Asia%2FShanghai", "/", ".ads.temu.com")))
Invoke-WebRequest -UseBasicParsing -Uri "https://ads.temu.com/api/v1/coconut/ad/ads_detail" `
-Method "POST" `
-WebSession $session `
-Headers @{
"authority"="ads.temu.com"
  "method"="POST"
  "path"="/api/v1/coconut/ad/ads_detail"
  "scheme"="https"
  "accept"="application/json, text/plain, */*"
  "accept-encoding"="gzip, deflate, br, zstd"
  "accept-language"="zh-CN,zh;q=0.9"
  "origin"="https://ads.temu.com"
  "priority"="u=1, i"
  "referer"="https://ads.temu.com/ad-list.html?_x_source=12&_x_sessn_id=2a7pcltlib&refer_page_name=adList&refer_page_id=22950_1785215143293_yo8t41kpur&refer_page_sn=22950"
  "sec-ch-ua"="`"Not;A=Brand`";v=`"8`", `"Chromium`";v=`"150`", `"Google Chrome`";v=`"150`""
  "sec-ch-ua-mobile"="?0"
  "sec-ch-ua-platform"="`"Windows`""
  "sec-fetch-dest"="empty"
  "sec-fetch-mode"="cors"
  "sec-fetch-site"="same-origin"
  "x-ad-request-id"="dd91f1d2-5eea-4dc8-97af-1277c63eb506"
  "x-document-referer"="https://ads.temu.com/ad-list.html?_x_source=12&_x_sessn_id=2a7pcltlib&refer_page_name=home&refer_page_id=22941_1785215136644_73yjftp5mx&refer_page_sn=22941&is_back=1"
  "x-phan-data"="0aeJx7xMxiYPiIeRVjtKG5hamRkYWJgYWxgYUOjGdoYGpoguAZmZsbIHimRoYInqmZoTFCn6mlsalJLADwGRRW"
} `
-ContentType "application/json;charset=UTF-8" `
-Body "{`"ad_status`":[],`"ad_advice_types`":[],`"page_size`":10,`"page_number`":1,`"specific_query_info`":`"`",`"sort_by`":0,`"sort_type`":`"desc`",`"start_time`":1785168000000,`"end_time`":1785228404598,`"need_calculate_goods_summary`":true,`"list_id`":`"d36d82df-4abb-4b14-95d5-ba57099b19b5`",`"columns_type`":22,`"selected_roas_type`":1,`"filter_cooperative_ad_type`":0,`"ad_phase`":-1}"