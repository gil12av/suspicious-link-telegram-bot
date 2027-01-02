# =============================================================================
# מותגים שנוכלים מתחזים אליהם, והדומיינים הרשמיים שלהם
#
# דומיין ברשימה הזו מקבל מהבוט "זו הכתובת הרשמית", ולכן טעות כאן מסוכנת:
# מוסיפים רק דומיין שנבדק מול מקור רשמי, ולעולם לא דומיין שבו כל אחד יכול לפתוח דף.
# =============================================================================

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class Brand:
    name: str  # איך השם מוצג למשתמש
    domains: Tuple[str, ...]  # כולל כל תת-דומיין
    keywords: Tuple[str, ...]  # השם כפי שהוא מופיע בכתובות
    # שם שהוא גם מילה רגילה או שם של עסקים אחרים: נחשב רק לצד מילה כמו login
    common_word: bool = False
    # אתר שגולשים מפרסמים בו תוכן: הכתובת רשמית, אבל הדף לא בהכרח
    user_content: bool = False


def _b(name, domains, keywords, **flags) -> Brand:
    return Brand(name, tuple(domains.split()), tuple(keywords.split()), **flags)


BRANDS = (
    # בנקים ותשלומים בישראל
    _b("בנק הפועלים", "bankhapoalim.co.il", "hapoalim bankhapoalim poalim"),
    _b("בנק לאומי", "leumi.co.il", "leumi bankleumi"),
    _b("בנק מזרחי טפחות", "mizrahi-tefahot.co.il", "mizrahi-tefahot tefahot"),
    _b("בנק דיסקונט", "discountbank.co.il", "discountbank"),
    _b("הבנק הבינלאומי", "fibi.co.il", "fibi"),
    _b("בנק יהב", "bank-yahav.co.il", "bank-yahav yahav"),
    _b("בנק מרכנתיל", "mercantile.co.il", "mercantile", common_word=True),
    _b("וואן זירו", "onezerobank.com", "onezerobank"),
    _b("ביט", "bitpay.co.il", "bit", common_word=True),
    _b("פייבוקס", "payboxapp.com", "paybox payboxapp"),
    _b("כאל", "cal-online.co.il", "cal-online"),
    _b("מקס", "max.co.il", "max", common_word=True),
    _b("ישראכרט", "isracard.co.il", "isracard"),
    # ממשלה, שירותים ובריאות
    _b("ממשלת ישראל", "gov.il", "govil gov-il"),
    _b("ביטוח לאומי", "btl.gov.il", "btl bituach-leumi bituachleumi"),
    _b("חברת החשמל", "iec.co.il", "iec", common_word=True),
    _b("רכבת ישראל", "rail.co.il", "israelrail israel-railways"),
    _b("כביש 6", "kvish6.co.il", "kvish6"),
    _b("כללית", "clalit.co.il", "clalit"),
    _b("מכבי שירותי בריאות", "maccabi4u.co.il", "maccabi4u"),
    _b("מאוחדת", "meuhedet.co.il", "meuhedet"),
    _b("לאומית שירותי בריאות", "leumit.co.il", "leumit"),
    # משלוחים
    _b("דואר ישראל", "israelpost.co.il", "israelpost israel-post postil"),
    _b("DHL", "dhl.com dhl.de", "dhl"),
    _b("FedEx", "fedex.com", "fedex"),
    _b("UPS", "ups.com", "ups", common_word=True),
    _b("USPS", "usps.com", "usps"),
    _b("Aramex", "aramex.com", "aramex"),
    _b("HFD", "hfd.co.il", "hfd", common_word=True),
    # תקשורת וקניות בישראל
    _b("בזק", "bezeq.co.il", "bezeq"),
    _b("סלקום", "cellcom.co.il", "cellcom"),
    _b("פרטנר", "partner.co.il", "partner", common_word=True),
    _b("פלאפון", "pelephone.co.il", "pelephone"),
    _b("הוט", "hot.net.il hotmobile.co.il", "hotmobile"),
    _b("שופרסל", "shufersal.co.il", "shufersal"),
    _b("סופר-פארם", "super-pharm.co.il", "super-pharm superpharm"),
    _b("אל על", "elal.com", "elal"),
    _b("יד2", "yad2.co.il", "yad2", user_content=True),
    # תשלומים ובנקים בעולם
    _b("PayPal", "paypal.com paypal.me", "paypal"),
    _b("Payoneer", "payoneer.com", "payoneer"),
    _b("Revolut", "revolut.com", "revolut"),
    _b("Wise", "wise.com", "wise transferwise", common_word=True),
    _b("Visa", "visa.com", "visa", common_word=True),
    _b("Mastercard", "mastercard.com", "mastercard"),
    _b("American Express", "americanexpress.com americanexpress.co.il", "americanexpress amex"),
    _b("Western Union", "westernunion.com", "westernunion western-union"),
    _b("Bank of America", "bankofamerica.com", "bankofamerica bank-of-america"),
    _b("Wells Fargo", "wellsfargo.com", "wellsfargo wells-fargo"),
    _b("Chase", "chase.com", "chase", common_word=True),
    _b("Citi", "citi.com citibank.com", "citibank citi", common_word=True),
    _b("HSBC", "hsbc.com hsbc.co.uk", "hsbc"),
    _b("Santander", "santander.com santander.co.uk", "santander"),
    _b("ING", "ing.com ing.nl", "ing", common_word=True),
    _b("RBC", "rbc.com rbcroyalbank.com", "rbc", common_word=True),
    _b("Crédit Agricole", "credit-agricole.fr credit-agricole.com", "creditagricole credit-agricole"),
    # קריפטו
    _b("Coinbase", "coinbase.com", "coinbase"),
    _b("Binance", "binance.com", "binance"),
    _b("Kraken", "kraken.com", "kraken", common_word=True),
    _b("KuCoin", "kucoin.com", "kucoin"),
    _b("MetaMask", "metamask.io", "metamask"),
    _b("Ledger", "ledger.com", "ledger", common_word=True),
    _b("Trezor", "trezor.io", "trezor"),
    _b("Trust Wallet", "trustwallet.com", "trustwallet trust-wallet"),
    # חשבונות ורשתות חברתיות
    _b("Google", "google.com google.co.il google.co.uk google.de google.fr google.it google.es google.ca google.co.jp google.com.br google.com.au gmail.com youtube.com youtu.be googleblog.blogspot.com google.github.io",
       "google gmail youtube", user_content=True),
    _b("Microsoft", "microsoft.com microsoftonline.com live.com office.com outlook.com hotmail.com office365.com "
       "cloud.microsoft aka.ms sharepoint.com microsoft.github.io",
       "microsoft office365 outlook hotmail onedrive sharepoint", user_content=True),
    _b("Apple", "apple.com icloud.com", "apple appleid icloud", common_word=True),
    _b("Facebook", "facebook.com fb.com fb.me messenger.com facebook.github.io", "facebook", user_content=True),
    _b("Instagram", "instagram.com", "instagram", user_content=True),
    _b("WhatsApp", "whatsapp.com wa.me", "whatsapp", user_content=True),
    _b("Telegram", "telegram.org t.me telegram.me", "telegram", user_content=True),
    _b("TikTok", "tiktok.com", "tiktok", user_content=True),
    _b("LinkedIn", "linkedin.com", "linkedin", user_content=True),
    _b("Discord", "discord.com discord.gg", "discord", user_content=True),
    _b("Snapchat", "snapchat.com", "snapchat", user_content=True),
    # קניות, בידור ונסיעות
    _b("Amazon", "amazon.com amazon.co.uk amazon.de amazon.fr amazon.it amazon.es amazon.ca amazon.co.jp amazon.in amazon.com.au amazon.com.br amazon.com.mx amazon.nl amazon.se amazon.pl amzn.to", "amazon"),
    _b("eBay", "ebay.com ebay.co.uk ebay.de ebay.fr ebay.it ebay.es ebay.com.au ebay.ca", "ebay", user_content=True),
    _b("AliExpress", "aliexpress.com", "aliexpress"),
    _b("Temu", "temu.com", "temu"),
    _b("Shein", "shein.com", "shein"),
    _b("Shopee", "shopee.com shopee.sg shopee.vn shopee.co.id shopee.ph shopee.co.th shopee.com.my shopee.com.br", "shopee"),
    _b("Booking", "booking.com", "booking", common_word=True, user_content=True),
    _b("Airbnb", "airbnb.com", "airbnb", user_content=True),
    _b("Netflix", "netflix.com", "netflix"),
    _b("Spotify", "spotify.com", "spotify", user_content=True),
    _b("Steam", "steampowered.com steamcommunity.com", "steamcommunity steampowered", user_content=True),
    _b("Roblox", "roblox.com", "roblox", user_content=True),
    _b("DocuSign", "docusign.com docusign.net", "docusign"),
    _b("Dropbox", "dropbox.com", "dropbox", user_content=True),
)

# מקומות שבהם כל אחד יכול לפתוח דף, גם אם הדומיין שייך לחברה מוכרת
PUBLIC_PAGE_HOSTS = (
    "sites.google.com", "docs.google.com", "drive.google.com", "script.google.com", "forms.gle",
    "forms.office.com", "sharepoint.com", "1drv.ms",
)

# שירותי אירוח חינמי שלא מסומנים ככאלה ברשימת הסיומות הציבורית
FREE_HOSTING = (
    "weebly.com", "wixsite.com", "godaddysites.com", "gitbook.io", "systeme.io", "webflow.io",
    "framer.app", "framer.website", "carrd.co", "glitch.me", "replit.app", "bolt.host", "umso.co",
    "etempurl.com", "temporary.site", "mystrikingly.com", "square.site", "typedream.app",
    "webnode.page", "jimdosite.com", "site123.me", "000webhostapp.com", "ngrok.io", "ngrok-free.app",
)

# מילים שנוכלים מוסיפים לכתובת כדי שתיראה כמו דף כניסה, תשלום או משלוח
LURE_WORDS = frozenset(
    "login signin logon auth verify verification verified secure security account accounts update confirm "
    "check wallet pay payment payments billing invoice refund support service services help official "
    "unlock recover recovery restore suspended track tracking delivery parcel package customs bonus gift "
    "prize claim free card bank online".split()
)
# מתוכן, אלה שנדירות גם באתרי אירוח תקינים, ולכן נחשבות סימן בפני עצמן
SUSPECT_WORDS = frozenset(
    "login signin logon verify verification verified secure account accounts confirm wallet payment billing "
    "refund unlock recover recovery restore suspended delivery parcel customs bonus gift prize claim "
    "official bank".split()
)
# מילים בהמשך הכתובת שמעידות על דף כניסה או "ערעור" מזויף. נבדקות רק באירוח משותף
SUSPECT_PATH_WORDS = frozenset("login signin logon verify verification appeal appeals wallet password".split())
