# המסע של מוישי – בניית APK

תיקייה זו מיועדת לקובץ המקור של המשחק.

## העלאת קובץ המקור
יש להעלות לכאן את קובץ ה-ZIP המקורי בשם המדויק `source.zip`.

הנתיב ב-GitHub צריך להיות: `moishi-platformer/source.zip`.

ה-ZIP צריך להכיל את `package.json` ישירות בשורש הארכיון, ולא בתוך תיקיית-על נוספת.

לאחר העלאת הקובץ GitHub Actions יתקין את התלויות, יבנה את המשחק, יעטוף אותו כאפליקציית Android באמצעות Capacitor וייצר APK.

ה-APK יופיע כ-Artifact בשם `moishi-platformer-apk` בריצת הבנייה בלשונית Actions.
