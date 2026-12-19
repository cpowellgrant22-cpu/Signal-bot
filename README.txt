MJH Signal Bot
Developed by M Jihan Hasan
==========================

Public Telegram bot — সব user ব্যবহার করতে পারবে।
Currency, Crypto, Commodity, Stock মিলিয়ে ৮৭টা মার্কেট,
১, ৫ ও ১৫ মিনিটের লাইভ সিগন্যাল।

চালানোর আগে
------------
১. .env.example ফাইলটার নাম বদলে .env করো।
২. .env ফাইলে BOT_TOKEN-এর জায়গায় BotFather-এর token বসাও।
৩. ADMIN_CHAT_ID ঠিক আছে কিনা দেখে নাও।

Token কারো সঙ্গে share কোরো না, GitHub-এও তুলো না।
Token ফাঁস হলে BotFather থেকে /revoke করে নতুন token নাও।

কম্পিউটার / VPS / Termux-এ চালানো
-----------------------------------
Python 3.10 বা তার নতুন সংস্করণ লাগবে।
কোনো pip package লাগবে না, সব standard library দিয়ে বানানো।

    python bot.py

Termux-এ:
    pkg install python
    python bot.py

Railway-তে চালানো
------------------
১. এই ফোল্ডারটা GitHub-এ তোলো (.env ফাইল তুলো না)।
২. Railway-তে New Project > Deploy from GitHub repo।
৩. Variables-এ BOT_TOKEN আর ADMIN_CHAT_ID বসাও।
৪. Procfile অনুযায়ী worker হিসেবে bot নিজে নিজে চলবে।

User command
------------
/start            মূল মেনু
/markets          মার্কেট বেছে নেওয়া
/signal BTCUSD 5m লাইভ সিগন্যাল
/signal EUR/USD 5m
/scan             সেরা Crypto সিগন্যালগুলো
/help             ব্যবহারের নিয়ম
/about            Bot সম্পর্কে

Admin command (শুধু admin-এর জন্য)
----------------------------------
/stats            মোট user, নতুন user, মোট সিগন্যাল
/broadcast লেখা   সব user-কে মেসেজ পাঠানো

নতুন user এলে admin-এর কাছে notification যাবে।
বন্ধ করতে .env-তে NOTIFY_NEW_USER=0 করে দাও।

ডেটা ও সতর্কতা
--------------
Crypto-র লাইভ ডেটা Binance থেকে, বাকিগুলো Yahoo Finance থেকে আসে।
শনি-রবিবার Forex, Commodity ও Stock মার্কেট বন্ধ থাকলে
Market Closed দেখিয়ে সিগন্যাল WAIT থাকবে।
Quotex-এর OTC পেয়ারের দাম বাইরের লাইভ ডেটার সঙ্গে মিলবে না।
কোনো সিগন্যালই ১০০% নিশ্চিত নয় — আগে ডেমোতে পরীক্ষা করো।
