"""Versioned, bilingual skill vocabulary for explicit and semantic extraction."""
from dataclasses import dataclass
from enum import StrEnum

from .text_preprocessor import normalize_text


class SkillCategory(StrEnum):
    PROGRAMMING_LANGUAGE = "programming_language"
    FRAMEWORK = "framework"
    DATABASE = "database"
    CLOUD_DEVOPS = "cloud_devops"
    AI_ML = "ai_ml"
    WEB_API = "web_api"
    DATA_ANALYSIS = "data_analysis"
    SOFTWARE_ENGINEERING = "software_engineering"
    SECURITY = "security"
    TESTING = "testing"
    TOOLS = "tools"
    SOFT_SKILL = "soft_skill"


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    name: str
    normalized_name: str
    category: SkillCategory
    aliases: tuple[str, ...] = ()


TAXONOMY_VERSION = "1.2.0"

_RAW = {
    SkillCategory.PROGRAMMING_LANGUAGE: [
        ("Python","python","פייתון"),("Java","java","ג'אווה"),("JavaScript","javascript","JS","ג'אווהסקריפט"),
        ("TypeScript","typescript","TS"),("C++","c++","CPP"),("C#","c#","C Sharp"),
        ("C","c"),("Go","go","Golang"),("Rust","rust"),("Kotlin","kotlin"),("Swift","swift"),
        ("PHP","php"),("Ruby","ruby"),("SQL","sql"),("MATLAB","matlab"),
        ("Bash","bash"),("PowerShell","powershell"),("HTML","html","HTML5"),("CSS","css","CSS3"),
    ],
    SkillCategory.FRAMEWORK: [
        ("React","react","React.js","ReactJS"),("Next.js","next.js","NextJS"),
        ("Node.js","node.js","NodeJS"),("Angular","angular"),("Vue.js","vue.js","VueJS"),
        ("FastAPI","fastapi"),("Flask","flask"),("Django","django"),
        ("Express.js","express.js","ExpressJS"),(".NET",".net","dotnet"),("ASP.NET","asp.net"),
        ("Spring Boot","spring_boot"),("Tailwind CSS","tailwind_css","Tailwind"),("Vite","vite"),
    ],
    SkillCategory.DATABASE: [
        ("PostgreSQL","postgresql","Postgres"),("MySQL","mysql"),("SQLite","sqlite"),
        ("MongoDB","mongodb"),("Redis","redis"),("Firebase","firebase"),("Firestore","firestore"),
        ("Elasticsearch","elasticsearch"),("Valkey","valkey"),
    ],
    SkillCategory.CLOUD_DEVOPS: [
        ("Docker","docker"),("Kubernetes","kubernetes","K8s"),("AWS","aws","Amazon Web Services"),
        ("Google Cloud","google_cloud","GCP"),("Azure","azure","Microsoft Azure"),
        ("CI/CD","ci_cd","Continuous Integration","Continuous Delivery"),("Terraform","terraform"),
        ("Linux","linux"),("GitHub Actions","github_actions"),("Grafana","grafana"),("Prometheus","prometheus"),
    ],
    SkillCategory.AI_ML: [
        ("Machine Learning","machine_learning","ML","למידת מכונה"),("Deep Learning","deep_learning","למידה עמוקה"),
        ("NLP","nlp","Natural Language Processing","עיבוד שפה טבעית"),
        ("Computer Vision","computer_vision","ראייה ממוחשבת"),("PyTorch","pytorch"),("TensorFlow","tensorflow"),
        ("Keras","keras"),("KerasCV","kerascv"),("BERT","bert"),("Transformers","transformers"),
        ("RAG","rag","Retrieval Augmented Generation"),("LLM","llm","Large Language Models","LLMs"),
        ("MCP","mcp","Model Context Protocol"),("AI Agents","ai_agents","Agentic AI","סוכני AI"),
        ("Gemini","gemini"),("scikit-learn","scikit_learn","sklearn"),("Diffusion Models","diffusion_models"),
        ("Sentiment Analysis","sentiment_analysis","ניתוח סנטימנט"),("Stable Diffusion","stable_diffusion"),
        ("Feature Selection","feature_selection","בחירת מאפיינים"),("Clustering","clustering","אשכולות"),
        ("Mixed Precision","mixed_precision"),("XLA","xla","Accelerated Linear Algebra"),
        ("N-grams","n_grams","N-gram","Ngrams"),
        ("Artificial Intelligence","artificial_intelligence","AI","בינה מלאכותית"),
    ],
    SkillCategory.WEB_API: [
        ("REST API","rest_api","REST APIs","RESTful API"),("IoT","iot","Internet of Things"),("GraphQL","graphql"),("WebSockets","websockets","Socket.io"),
        ("OAuth","oauth"),("JWT","jwt"),("Webhooks","webhooks","Webhook"),
    ],
    SkillCategory.DATA_ANALYSIS: [
        ("NumPy","numpy"),("Pandas","pandas"),("SciPy","scipy"),("Data Analysis","data_analysis","ניתוח נתונים"),
        ("Statistics","statistics","Statistical Analysis","סטטיסטיקה"),("Data Mining","data_mining","כריית נתונים"),
        ("Image Processing","image_processing","עיבוד תמונה"),
        ("Linear Algebra","linear_algebra","אלגברה לינארית"),("Graph Theory","graph_theory","תורת הגרפים"),
    ],
    SkillCategory.SOFTWARE_ENGINEERING: [
        ("Data Structures","data_structures","מבני נתונים"),("Algorithms","algorithms","אלגוריתמים"),
        ("Microservices","microservices","Microservice Architecture"),("System Design","system_design","ארכיטקטורת מערכות"),
        ("OOP","oop","Object-Oriented Programming","תכנות מונחה עצמים"),("Agile","agile"),("Scrum","scrum"),
    ],
    SkillCategory.SECURITY: [("Cryptography","cryptography","קריפטוגרפיה"),("Authentication","authentication"),("Encryption","encryption")],
    SkillCategory.TESTING: [("Pytest","pytest"),("Unit Testing","unit_testing","Unit Tests"),("Integration Testing","integration_testing"),
        ("Test Automation","test_automation","Automated Testing","אוטומציה של בדיקות"),("Playwright","playwright"),("Selenium","selenium"),("Cypress","cypress")],
    SkillCategory.TOOLS: [("Make automation","make_automation","Make.com","Integromat","Make Academy"),("Git","git"),("GitHub","github"),("VS Code","vs_code","Visual Studio Code"),("Jupyter","jupyter"),("Google Colab","google_colab","Colab")],
    SkillCategory.SOFT_SKILL: [("Teamwork","teamwork","עבודת צוות"),("Communication","communication","תקשורת בין אישית"),
        ("Problem Solving","problem_solving","פתרון בעיות"),("Time Management","time_management","ניהול זמן")],
}

SKILLS = tuple(SkillDefinition(name, key, category, tuple(aliases))
               for category, entries in _RAW.items() for name,key,*aliases in entries)


def build_alias_index(skills: tuple[SkillDefinition, ...] = SKILLS):
    result: dict[str, SkillDefinition] = {}
    for skill in skills:
        for alias in (skill.name, *skill.aliases):
            key=normalize_text(alias).text
            if not key:
                raise ValueError("Empty skill alias.")
            if key in result and result[key] != skill:
                raise ValueError(f"Duplicate alias: {key}")
            result[key]=skill
    return result


ALIASES = build_alias_index()
