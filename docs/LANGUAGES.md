# Languages

[Try the website](https://heybaxi.vercel.app/) · [Back to the project](../README.md)

Baxi supports **23 language choices**: English and 22 Indian ones. Say "speak in Tamil", start talking in another language, or pick one on
the website, the laptop page or in the phone app. Its voice, the robot's screen, the pages and the app all change.

Voice quality varies, especially in the twelve languages that borrow another voice. The table describes configured capabilities. [See what was tested](STATUS.md#tested-with-real-sarvam).

![The same screens in every language](screens/every_language.png)

| Language | Code | Hears you | Speaks | Calls you | Screen, pages and app |
| --- | --- | --- | --- | --- | --- |
| English | `en-IN` | yes | own voice | yes | yes |
| हिंदी Hindi | `hi-IN` | yes | own voice | yes | yes |
| ಕನ್ನಡ Kannada | `kn-IN` | yes | own voice | yes | yes |
| বাংলা Bengali | `bn-IN` | yes | own voice | yes | yes |
| ગુજરાતી Gujarati | `gu-IN` | yes | own voice | yes | yes |
| മലയാളം Malayalam | `ml-IN` | yes | own voice | yes | yes |
| मराठी Marathi | `mr-IN` | yes | own voice | yes | yes |
| ଓଡ଼ିଆ Odia | `od-IN` | yes | own voice | yes | yes |
| ਪੰਜਾਬੀ Punjabi | `pa-IN` | yes | own voice | yes | yes |
| தமிழ் Tamil | `ta-IN` | yes | own voice | yes | yes |
| తెలుగు Telugu | `te-IN` | yes | own voice | yes | yes |
| অসমীয়া Assamese | `as-IN` | yes | nearest voice | yes | yes |
| डोगरी Dogri | `doi-IN` | yes | nearest voice | in English | yes |
| मैथिली Maithili | `mai-IN` | yes | nearest voice | in English | yes |
| नेपाली Nepali | `ne-IN` | yes | nearest voice | in English | yes |
| संस्कृतम् Sanskrit | `sa-IN` | yes | nearest voice | in English | yes |
| सिन्धी Sindhi | `sd-IN` | yes | nearest voice | in English | yes |
| اردو Urdu | `ur-IN` | yes | nearest voice | in English | yes |
| कोंकणी Konkani | `kok-IN` | mixed | nearest voice | in English | yes |
| کٲشُر Kashmiri | `ks-IN` | mixed | nearest voice | in English | yes |
| बड़ो Bodo | `brx-IN` | weak, better to type | nearest voice | in English | yes |
| ꯃꯤꯇꯩꯂꯣꯟ Manipuri | `mni-IN` | weak, better to type | nearest voice | in English | yes |
| ᱥᱟᱱᱛᱟᱲᱤ Santali | `sat-IN` | weak, better to type | nearest voice | in English | yes |

"Nearest voice" means Bulbul has no voice for that language yet, so Baxi uses the closest one. "In English" means Voice Agents don't speak it yet.
English, Hindi and Kannada are Baxi's own sentences and rules; the other twenty go through Sarvam Translate.

A yes is matched with fixed words in the language you really spoke. A translation never counts as a yes. In the twenty translated
languages, your own task names and the first pages Baxi writes stay in English. How each one did: [docs/STATUS.md](STATUS.md).
