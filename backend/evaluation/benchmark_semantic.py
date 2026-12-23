"""Reproducible, synthetic bilingual benchmark. No private resumes or network inference."""
import json
import time
from app.ml.semantic_extractor import MINILM,E5,REVISIONS,LocalEncoder,similarities,best_matches

DEV = [
    ("Built web endpoints that accept GET and POST and exchange JSON.","rest_api"),
    ("כתבתי בדיקות שבודקות כל פונקציה בנפרד","unit_testing"),
    ("Analyzed records to discover trends and patterns.","data_analysis"),
    ("עבדתי עם חברי הקבוצה כדי לסיים את המשימה המשותפת","teamwork"),
    ("Implemented secure user login and identity checks.","authentication"),
    ("הטמעתי תהליך אוטומטי שמריץ בדיקות ובונה את הקוד בכל שינוי","ci_cd"),
    ("Designed a user interface for a plant monitoring dashboard.",None),
    ("Developed a computer vision classifier for leaf images.",None),
    ("כתבתי אפליקציה למעקב אחר מזג האוויר",None),
    ("בניתי מערכת הצגת תמונות באתר",None),
]
TEST = [
    ("Created HTTP routes returning JSON objects for client requests.","rest_api"),
    ("בניתי ממשק בקשות HTTP לשליפת משאבים והחזרת JSON","rest_api"),
    ("Tested individual methods in isolation using assertions.","unit_testing"),
    ("בדקתי פונקציות בודדות באמצעות מקרי בדיקה מבודדים","unit_testing"),
    ("Explored large datasets and summarized statistical trends.","data_analysis"),
    ("ניתחתי נתונים כדי למצוא מגמות ולהציג תובנות","data_analysis"),
    ("Worked closely with other developers to deliver a shared application.","teamwork"),
    ("שיתפתי פעולה עם קבוצת מפתחים לסיום מערכת משותפת","teamwork"),
    ("Implemented account sign-in and checks of user identity.","authentication"),
    ("מימשתי מערכת כניסת משתמשים ואימות זהות","authentication"),
    ("Automated builds, checks and deployment after every commit.","ci_cd"),
    ("יצרתי תהליך שמבצע בנייה בדיקות ופריסה אוטומטית של הקוד","ci_cd"),
    ("Created a mobile application for tracking exercise.",None),
    ("Designed a data entry form with a color palette.",None),
    ("Built an image segmentation model for satellite photos.",None),
    ("פיתחתי משחק מחשב עם תפריט אינטראקטיבי",None),
    ("כתבתי דוח על שוק ההון",None),
    ("בניתי דף להצגת תחזית מזג האוויר",None),
]

def evaluate(scores, data, threshold, margin):
    expected=[label for _,label in data]
    predicted=list(best_matches(scores,threshold,margin))
    tp=sum(p is not None and p==e for p,e in zip(predicted,expected))
    fp=sum(p is not None and p!=e for p,e in zip(predicted,expected))
    fn=sum(e is not None and p!=e for p,e in zip(predicted,expected))
    precision=tp/(tp+fp) if tp+fp else 0
    recall=tp/(tp+fn) if tp+fn else 0
    return dict(precision=precision, recall=recall, f1=2*precision*recall/(precision+recall) if precision+recall else 0,
                tp=tp,fp=fp,fn=fn)

def benchmark():
    result=[]
    for model in (MINILM,E5):
        encoder=LocalEncoder(model,REVISIONS[model])
        t=time.monotonic()
        dev=similarities(encoder,[phrase for phrase,_ in DEV])
        cold=time.monotonic()-t
        candidates=[(evaluate(dev,DEV,th,margin),th,margin)
                    for th in (0.45,0.5,0.55,0.6,0.65,0.7,0.75,0.8,0.85,0.9,0.95)
                    for margin in (0.02,0.04,0.06,0.08,0.1)]
        quality,threshold,margin=max(candidates,key=lambda item:(item[0]["precision"]>=0.9,item[0]["f1"],item[0]["precision"],item[1],item[2]))
        t=time.monotonic()
        test=similarities(encoder,[phrase for phrase,_ in TEST])
        warm=time.monotonic()-t
        result.append(dict(model=model,revision=REVISIONS[model],threshold=threshold,margin=margin,
                           dev=quality,test=evaluate(test,TEST,threshold,margin),
                           cold_seconds=round(cold,3),warm_seconds=round(warm,3)))
    return result

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2))
