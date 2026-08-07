$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$session.UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
$session.Cookies.Add((New-Object System.Net.Cookie("api_uid", "CmyoLGoWwWHDRDgFLznPAg==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_bee", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("njrpl", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("dilx", "9q_BImkagUS2ijooVLMRX", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("hfsc", "L3yNcYE37z/x1pXOeA==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("user_uin", "BB5VDKRLR37DH2NBMA7QP3Y5XNUTSLLP7RSCW5EW", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_nano_fp", "GWiVbWDV7_DVbjijiOive#9nLqvTk4R7A5RfIBX-wKA", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("x-hng", "lang=zh-CN&domain=agentseller-us.temu.com", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("timezone", "Asia%2FShanghai", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("img_sup", "avif%2Cwebp", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("sessionType", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("AccessToken", "SUHOY4KAH73KT4PCBEOBN7QS2IMAYXJMMYKC4FPKGJ2VT5ANOLJA0110d30bf75c", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("isLogin", "1783940047532", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("region", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("seller_temp", "N_eyJ0IjoiY0pzYXZCRFJlTmZkUWphVkg5blZjRW4yTmtZaDNIZ0NHZGdCR0V3T1M0R2h4UnEwU3Bhcnlad2JKdlhRTHZSVXpEUzJBZmpmK3h3YWhqQk9xOVpPeEE9PSIsInYiOjEsInMiOjEwMDAxLCJ1IjoyOTgzMzI5MTk5NDAxMX0=", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("mallid", "634418217808961", "/", "agentseller-us.temu.com")))
Invoke-WebRequest -UseBasicParsing -Uri "https://agentseller-us.temu.com/api/flow/analysis/list" `
-Method "POST" `
-WebSession $session `
-Headers @{
"authority"="agentseller-us.temu.com"
  "method"="POST"
  "path"="/api/flow/analysis/list"
  "scheme"="https"
  "accept"="*/*"
  "accept-encoding"="gzip, deflate, br, zstd"
  "accept-language"="zh-CN,zh;q=0.9,en;q=0.8"
  "anti-content"="0GWsxOKdeFIKKeThDEWwJYbtCVwxEkQUiVYlZlQlR8pzNi9NlppwR9TeQoUUkYb1yH_56LLdd4eswfAdZjJvafHeyoK_EeAvmNveU30Axz1PpjouVkqGXIFCYkFmDnsFJCWltevrEtWWAVnJZUdr_PqwubQmG-32rLhVLElahSsh7tICDm9VuKuD2SMUoqOA4tMX1zbW8Tt7TnmZtAbcRK-J2q535nvMWIgSmeSxIkjHj6dptj36in3HXb6XhgJiJprwaMkE6mcHkh4Ye6pbzKbIWt3Bkh5sTxDLXCzzkI0L82n7DBmCw3KDYICmMImDZgrMLhb6EeSshfbIhgJnRnSNJLmx_8hwai_khDbL33FBU52_FuRXQiEO6-l6bZJwWLwHYnUuN6WsjRRjFLVf-XC6sSVfwDm9cRVFgNg5YTbaNE-m5txIW7O8GggEpKM2eu8hPI7E19efa2285hvyzzaIUsSJ7USygXUHpRaD7kgSwECpfHNnRVjdW0-g5W1UeRDGFEhWXsnuMhIMoGuiroQUeunwPpws6QFbWHxHC_AAxSL_lTd3hFy737Pcs7BrH_M4_9FBHw6h3Id0Ml4wC-ukgOWxCJ8uw9gBcL40uX0GwSWQMlgOhSdQUv-l3GUZTIxg5eoLLL-SBlMspqeDAtG5uL50odriIs5TUcZPE8lUyAB15vV7puqGlUYNVqpcjq4aJLkwqW9Y0pBMF0QzWR5SbWGNd66lCcZ-vt-1pvA16ddDpz_0B_--TQCHc1j5WPDSNXAt8GpaVfXuQHrk"
  "cache-control"="max-age=0"
  "mallid"="634418217808961"
  "origin"="https://agentseller-us.temu.com"
  "priority"="u=1, i"
  "referer"="https://agentseller-us.temu.com/main/flux-analysis"
  "sec-ch-ua"="`"Not;A=Brand`";v=`"8`", `"Chromium`";v=`"150`", `"Google Chrome`";v=`"150`""
  "sec-ch-ua-mobile"="?0"
  "sec-ch-ua-platform"="`"Windows`""
  "sec-fetch-dest"="empty"
  "sec-fetch-mode"="cors"
  "sec-fetch-site"="same-origin"
} `
-ContentType "application/json" `
-Body "{`"pageSize`":30,`"pageNumber`":1,`"timeDimension`":0}"




$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$session.UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
$session.Cookies.Add((New-Object System.Net.Cookie("api_uid", "CmyoLGoWwWHDRDgFLznPAg==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_bee", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("njrpl", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("dilx", "9q_BImkagUS2ijooVLMRX", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("hfsc", "L3yNcYE37z/x1pXOeA==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("user_uin", "BB5VDKRLR37DH2NBMA7QP3Y5XNUTSLLP7RSCW5EW", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_nano_fp", "GWiVbWDV7_DVbjijiOive#9nLqvTk4R7A5RfIBX-wKA", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("x-hng", "lang=zh-CN&domain=agentseller-us.temu.com", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("timezone", "Asia%2FShanghai", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("img_sup", "avif%2Cwebp", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("sessionType", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("AccessToken", "SUHOY4KAH73KT4PCBEOBN7QS2IMAYXJMMYKC4FPKGJ2VT5ANOLJA0110d30bf75c", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("isLogin", "1783940047532", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("region", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("seller_temp", "N_eyJ0IjoiY0pzYXZCRFJlTmZkUWphVkg5blZjRW4yTmtZaDNIZ0NHZGdCR0V3T1M0R2h4UnEwU3Bhcnlad2JKdlhRTHZSVXpEUzJBZmpmK3h3YWhqQk9xOVpPeEE9PSIsInYiOjEsInMiOjEwMDAxLCJ1IjoyOTgzMzI5MTk5NDAxMX0=", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("mallid", "634418219584766", "/", "agentseller-us.temu.com")))
Invoke-WebRequest -UseBasicParsing -Uri "https://agentseller-us.temu.com/api/flow/analysis/list" `
-Method "POST" `
-WebSession $session `
-Headers @{
"authority"="agentseller-us.temu.com"
  "method"="POST"
  "path"="/api/flow/analysis/list"
  "scheme"="https"
  "accept"="*/*"
  "accept-encoding"="gzip, deflate, br, zstd"
  "accept-language"="zh-CN,zh;q=0.9,en;q=0.8"
  "anti-content"="0GWBxObdZK9KKeLhDMawdYbWYY-MD9er_0lZlDRj9NxdRcy5NmuNjr1M2CNNZXTWqK6_q_DVu5BIUpPKxqItvdeh8DMjE32xe7e08w0dwz2VqeUVLBXvsPEBIssmXDlDwln1mSehLJBneDpdBk1euTOA33mvrb0vfWP24FmvmknbMGntgndismxAN5wBChcPj0XEYlzzo8RsNsjBMwJoMAtxgEojYMgm2Nb8uAh-gUglmKcbh3ssIXeegUbg8RCPMVJ2uPcKAhdXInQUrstql02_QfDaEW5hcsIyAk2seD-dD7DdxBQUMK8vyOrVshuBLyp8hVOv3P2S1k-o-dvLk5SMXXzv1ti6IMKiJCQ8wGtgnTjL8Sf5j8cCSPaKZNafSNT2MVC1HRuoYXL0xuGqc9H-LacbsGPDCA0ynompF1ep2MaVp3_BGIXZ17PfLFl8Q9kSnjmhM6Bgae4V2zx2Qv5kxIHqqT7638QqwzhVK0qU0oq2YrioCcRjhjDbhHuGFwGamacrNusLtVfol5mszmlqSF7OyXqZhvUytH95dUvdjQlCSY8pNumyHy9tnmrczqVqbzgzmJOvFQ-r_ciGHnIOGYlWLkHOrUdO2a-Tl55Ws3sOSEzrZe4pU38kAMQY0futWs8fGawaLByd5lBBHYxMgV__HuT_YcwNF0CIo6Y_v6S4obct4urwGGKWflxDPW49BpIuP6HzNNQZpl-3eA-1xsAm1OW2aV6ZpmdmvuFz7VmKpmleB_D_YuGu5VoF2PPiVrZnKgv9_SIlWyXuQHvA"
  "cache-control"="max-age=0"
  "mallid"="634418219584766"
  "origin"="https://agentseller-us.temu.com"
  "priority"="u=1, i"
  "referer"="https://agentseller-us.temu.com/main/flux-analysis"
  "sec-ch-ua"="`"Not;A=Brand`";v=`"8`", `"Chromium`";v=`"150`", `"Google Chrome`";v=`"150`""
  "sec-ch-ua-mobile"="?0"
  "sec-ch-ua-platform"="`"Windows`""
  "sec-fetch-dest"="empty"
  "sec-fetch-mode"="cors"
  "sec-fetch-site"="same-origin"
} `
-ContentType "application/json" `
-Body "{`"pageSize`":30,`"pageNumber`":1,`"timeDimension`":0}"




$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$session.UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
$session.Cookies.Add((New-Object System.Net.Cookie("api_uid", "CmyoLGoWwWHDRDgFLznPAg==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_bee", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("njrpl", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("dilx", "9q_BImkagUS2ijooVLMRX", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("hfsc", "L3yNcYE37z/x1pXOeA==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("user_uin", "BB5VDKRLR37DH2NBMA7QP3Y5XNUTSLLP7RSCW5EW", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_nano_fp", "GWiVbWDV7_DVbjijiOive#9nLqvTk4R7A5RfIBX-wKA", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("x-hng", "lang=zh-CN&domain=agentseller-us.temu.com", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("timezone", "Asia%2FShanghai", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("img_sup", "avif%2Cwebp", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("sessionType", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("AccessToken", "SUHOY4KAH73KT4PCBEOBN7QS2IMAYXJMMYKC4FPKGJ2VT5ANOLJA0110d30bf75c", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("isLogin", "1783940047532", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("region", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("seller_temp", "N_eyJ0IjoiY0pzYXZCRFJlTmZkUWphVkg5blZjRW4yTmtZaDNIZ0NHZGdCR0V3T1M0R2h4UnEwU3Bhcnlad2JKdlhRTHZSVXpEUzJBZmpmK3h3YWhqQk9xOVpPeEE9PSIsInYiOjEsInMiOjEwMDAxLCJ1IjoyOTgzMzI5MTk5NDAxMX0=", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("mallid", "634418227131494", "/", "agentseller-us.temu.com")))
Invoke-WebRequest -UseBasicParsing -Uri "https://agentseller-us.temu.com/api/flow/analysis/list" `
-Method "POST" `
-WebSession $session `
-Headers @{
"authority"="agentseller-us.temu.com"
  "method"="POST"
  "path"="/api/flow/analysis/list"
  "scheme"="https"
  "accept"="*/*"
  "accept-encoding"="gzip, deflate, br, zstd"
  "accept-language"="zh-CN,zh;q=0.9,en;q=0.8"
  "anti-content"="0GWBxObdiF9V_eShDMlKvbPRu5-MC9EKP-1YlpbgTSIgz_iSj5TmwVz3igb4SblGjGWilsaiExI90RttpEkI2PI1KiekbpVONWzXnKrOEOEptwGOLbJQ9m4ukqORCjtX8YXW1RILVO9x3480QUnQcO3NLvpo9u--05e4acR8DsmGH7Hp--NX04UIstoudq9mfXJAaP2XWtg7ShuXhs5Mtu8ilz4FOQPwRbWdR3fw5X0JHhqghLutyuhZ7tfiJebShWShaXMvXMAnI_HglDZIUtCauhgGh9B3_n6KgtDsdT4byG6w1mTablV90flbbXrTshMWchn8o7SkMq8CA4X2UPYwgPGO2I9I_BQU3UgEHjA0n30t-_nrOyoSBZS3J7vxTLdKe_oeY5VLVcNdTz7oIFOVTpfYxE-OUA7H0372-68PjsBMSlpJDo3pr5lOO5mg25CI9rQ9AGnZFYeb6Bjo5vKMgmtxmmkatRzQjkl8-odsp105UwZJzLw5TK690rp2gxUrirQKHQCtL2odVeOocSweBi3oTfVdoP5aCrlL9elyVGsj_EuFOjzN06kAj0HPN1cRa9k68Upm1KhlTKMRykpPDX-WMHDzIbCxsB8SiVFD2UR3PHDorwiwUvWLpxIbstKcsBCBwGfjRcXSzN0huNtzD-IlfJ440Br5NbNQDHONhLjCQDxbdnxwGPhlhGSF07WApE1XTDbd5jYFBvy-YU3XFWvEFPU1IhLlY3S5pr0C7_nJ2WaOD82KgnnxlPHO-eu"
  "cache-control"="max-age=0"
  "mallid"="634418227131494"
  "origin"="https://agentseller-us.temu.com"
  "priority"="u=1, i"
  "referer"="https://agentseller-us.temu.com/main/flux-analysis"
  "sec-ch-ua"="`"Not;A=Brand`";v=`"8`", `"Chromium`";v=`"150`", `"Google Chrome`";v=`"150`""
  "sec-ch-ua-mobile"="?0"
  "sec-ch-ua-platform"="`"Windows`""
  "sec-fetch-dest"="empty"
  "sec-fetch-mode"="cors"
  "sec-fetch-site"="same-origin"
} `
-ContentType "application/json" `
-Body "{`"pageSize`":30,`"pageNumber`":1,`"timeDimension`":0}"



$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$session.UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
$session.Cookies.Add((New-Object System.Net.Cookie("api_uid", "CmyoLGoWwWHDRDgFLznPAg==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_bee", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("njrpl", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("dilx", "9q_BImkagUS2ijooVLMRX", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("hfsc", "L3yNcYE37z/x1pXOeA==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("user_uin", "BB5VDKRLR37DH2NBMA7QP3Y5XNUTSLLP7RSCW5EW", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_nano_fp", "GWiVbWDV7_DVbjijiOive#9nLqvTk4R7A5RfIBX-wKA", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("x-hng", "lang=zh-CN&domain=agentseller-us.temu.com", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("timezone", "Asia%2FShanghai", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("img_sup", "avif%2Cwebp", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("sessionType", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("AccessToken", "SUHOY4KAH73KT4PCBEOBN7QS2IMAYXJMMYKC4FPKGJ2VT5ANOLJA0110d30bf75c", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("isLogin", "1783940047532", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("region", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("seller_temp", "N_eyJ0IjoiN1J3Ym54QWVoQnNFWmJMT05LT3pMQkoyckpId0xWQVVsdXdBQXpxbG1oQlcyNkE3NnFSL1R4ZmZIQ2hWcmp6RXJDeFZ5ejJpeHVKODFYRGwrNVljMlE9PSIsInYiOjEsInMiOjEwMDAxLCJ1IjozMDA4NDcyMDY3NDAwOX0=", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("mallid", "634418220309759", "/", "agentseller-us.temu.com")))
Invoke-WebRequest -UseBasicParsing -Uri "https://agentseller-us.temu.com/api/flow/analysis/list" `
-Method "POST" `
-WebSession $session `
-Headers @{
"authority"="agentseller-us.temu.com"
  "method"="POST"
  "path"="/api/flow/analysis/list"
  "scheme"="https"
  "accept"="*/*"
  "accept-encoding"="gzip, deflate, br, zstd"
  "accept-language"="zh-CN,zh;q=0.9,en;q=0.8"
  "anti-content"="0GWsxOK79GRhHekrvX3QqicT1-RQBeUsmfFQMUoqmAvUMhv9MIobmh2cCQaOEmEqrkp-Hu5foLzzrgh3QayEgVqthqt8IR3BO459g6gpy6XQzMEUssuNmpDdfVono_OtHxdjgKKdoLCidqjIgtzz6tHty7-4kqM1_JzzB07LYMo3PfBbibLhYu1rzujz5shxj4bScFZDRIZtD2zOFHw5LdmboPspHVAs7yoxVRL5IpLCxS_p0x3dohVkJ7ijoxflavZTCEeXpOC6T2ceKeqx93vvqB6DzgnKweQEBINaU0pwR0XuA3AQF_1Ne-w4krei4U9VkdnuKDK6b8OBQEpReHwiHneJq4CYqyVqtav_9rhfNk2tOt2u4kKu4Nq0R7CAq9_ehmrEJBdWnhOzJBK-J6wuuunSf1V8l1dsbPL0P3vh-Yzt0kkhFRRvH1tWjDGscgu41wbEc410AzS1bl4KFCgTADBUDVlYhd_ev2jSptAlUMH7QjN-4HeDGCbjx3mRSRaGnT8XzyPR5WRnLOvC_UO7aOXuQHrg"
  "cache-control"="max-age=0"
  "mallid"="634418220309759"
  "origin"="https://agentseller-us.temu.com"
  "priority"="u=1, i"
  "referer"="https://agentseller-us.temu.com/main/flux-analysis"
  "sec-ch-ua"="`"Not;A=Brand`";v=`"8`", `"Chromium`";v=`"150`", `"Google Chrome`";v=`"150`""
  "sec-ch-ua-mobile"="?0"
  "sec-ch-ua-platform"="`"Windows`""
  "sec-fetch-dest"="empty"
  "sec-fetch-mode"="cors"
  "sec-fetch-site"="same-origin"
} `
-ContentType "application/json" `
-Body "{`"pageSize`":30,`"pageNumber`":1,`"timeDimension`":0}"







$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$session.UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
$session.Cookies.Add((New-Object System.Net.Cookie("api_uid", "CmyoLGoWwWHDRDgFLznPAg==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_bee", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("njrpl", "nh8OHpj4vcrzKOgmRCP4w6bcsFrdQdOb", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("dilx", "9q_BImkagUS2ijooVLMRX", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("hfsc", "L3yNcYE37z/x1pXOeA==", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("user_uin", "BB5VDKRLR37DH2NBMA7QP3Y5XNUTSLLP7RSCW5EW", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("_nano_fp", "GWiVbWDV7_DVbjijiOive#9nLqvTk4R7A5RfIBX-wKA", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("x-hng", "lang=zh-CN&domain=agentseller-us.temu.com", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("timezone", "Asia%2FShanghai", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("img_sup", "avif%2Cwebp", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("sessionType", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("AccessToken", "SUHOY4KAH73KT4PCBEOBN7QS2IMAYXJMMYKC4FPKGJ2VT5ANOLJA0110d30bf75c", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("isLogin", "1783940047532", "/", ".temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("region", "0", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("seller_temp", "N_eyJ0IjoiN1J3Ym54QWVoQnNFWmJMT05LT3pMQkoyckpId0xWQVVsdXdBQXpxbG1oQlcyNkE3NnFSL1R4ZmZIQ2hWcmp6RXJDeFZ5ejJpeHVKODFYRGwrNVljMlE9PSIsInYiOjEsInMiOjEwMDAxLCJ1IjozMDA4NDcyMDY3NDAwOX0=", "/", "agentseller-us.temu.com")))
$session.Cookies.Add((New-Object System.Net.Cookie("mallid", "634418220793144", "/", "agentseller-us.temu.com")))
Invoke-WebRequest -UseBasicParsing -Uri "https://agentseller-us.temu.com/api/flow/analysis/list" `
-Method "POST" `
-WebSession $session `
-Headers @{
"authority"="agentseller-us.temu.com"
  "method"="POST"
  "path"="/api/flow/analysis/list"
  "scheme"="https"
  "accept"="*/*"
  "accept-encoding"="gzip, deflate, br, zstd"
  "accept-language"="zh-CN,zh;q=0.9,en;q=0.8"
  "anti-content"="0GWs0OBdiGwK1KzhkMBFjGmX2VpztoVLHUd1bdlQyVbRucguw47xyYex0Gp7WjBVVSR07WoqJoU4o--tfgHNEhxLQyeP8Y9NCMf4n-zwTZfoOWmZ9-gfMCbfkJEpbRnCCTC5cAgTV4bWjOMePkfq55aYpd5VWCkNOjjebF8bXnDbqnvE6lRwTCws0mlDQ8O4XMHJhBsmCPMn2hLlQCPnlH5JeQsyvnvicPenU9tJzLdM_jEf_fGrCqXmKGUMH8K-JeWTDqKOljeT1vitxkkUsnv9W8gVTZkTbJdDx_kUW68xtv06hZI4O3jIl80WQDcPhHmfmXvGXhBth3FMEB3MtdK02hy-xRZP3skvjnNOs30Hw7gkAAmwbHbZpkQa67aU4yjrN0uoG4qRJ8a05qWFX7ukALVRM2LJ7gV604_77KRaGI35aKF5-jB1Zl-Tt-TwCPSTMbJBUnZ5ICalqPwg2MTZV5LV_7iKXTf7qYdRihgFoaFACN4jenihppq4eNpf8OOkdvQvHHU0HM81uG0dgHnxpxpUOpoKY17DBarbaHGVGZT1ylQJYJACHq-mHkP-Z10GEgjs7wrZzaTqh2o9JtHZkdWqGlu71vU96Hew7ksqZotFGRYDNvdsRZXvbCv4vXmyKbvWGK4RrqP3oUdy2ysAsu0DgeGB-RyG-K__6Mh-CRf6XfdGKpa_UPxWMW5_P1sXUX6LBWoHAwutuJYf4y1SJES1DQtonsxA54gCaGYQ_bN1dDwZap28PnriSPpOgK2"
  "cache-control"="max-age=0"
  "mallid"="634418220793144"
  "origin"="https://agentseller-us.temu.com"
  "priority"="u=1, i"
  "referer"="https://agentseller-us.temu.com/main/flux-analysis"
  "sec-ch-ua"="`"Not;A=Brand`";v=`"8`", `"Chromium`";v=`"150`", `"Google Chrome`";v=`"150`""
  "sec-ch-ua-mobile"="?0"
  "sec-ch-ua-platform"="`"Windows`""
  "sec-fetch-dest"="empty"
  "sec-fetch-mode"="cors"
  "sec-fetch-site"="same-origin"
} `
-ContentType "application/json" `
-Body "{`"pageSize`":30,`"pageNumber`":1,`"timeDimension`":0}"