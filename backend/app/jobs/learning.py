"""A small versioned catalog of free-to-read official learning materials."""
from dataclasses import dataclass
from app.jobs.matching import SkillMatch

CATALOG_VERSION = "2026-12-24"

@dataclass(frozen=True)
class Resource:
    title: str
    provider: str
    url: str
    skills: tuple[str, ...]
    format: str = "course"

CATALOG = (
    Resource("CS50's Introduction to Programming with Python","Harvard University",
             "https://cs50.harvard.edu/python/",("python","oop","unit_testing")),
    Resource("CS50's Introduction to Computer Science","Harvard University",
             "https://cs50.harvard.edu/x/",("c","algorithms","data_structures","sql","html","css","javascript")),
    Resource("CS50's Introduction to AI with Python","Harvard University",
             "https://cs50.harvard.edu/ai/",("artificial_intelligence","machine_learning")),
    Resource("Full Stack Open","University of Helsinki","https://fullstackopen.com/en/",
             ("javascript","react","node.js","mongodb","graphql","typescript","rest_api","ci_cd")),
    Resource("LLM Course","Hugging Face","https://huggingface.co/learn/llm-course/chapter1/1",
             ("nlp","llm","transformers")),
    Resource("AI Agents Course","Hugging Face","https://huggingface.co/learn/agents-course/unit0/introduction",
             ("ai_agents","rag","llm")),
    Resource("Model Context Protocol Course","Hugging Face","https://huggingface.co/learn/mcp-course/unit0/introduction",
             ("mcp", "ai_agents")),
    Resource("Setting Up My First Scenario","Make Academy","https://academy.make.com/courses/FoundationC01",
             ("make_automation",)),
    Resource("Introduction to HTTP","Make Academy","https://academy.make.com/courses/IntermediateC03",
             ("make_automation","rest_api","webhooks")),
    Resource("GitHub Skills","GitHub","https://skills.github.com/",("github","git","github_actions","ci_cd")),
    Resource("PostgreSQL Tutorial","PostgreSQL Global Development Group",
             "https://www.postgresql.org/docs/current/tutorial.html",("postgresql","sql"),"tutorial"),
    Resource("Get started with Docker","Docker","https://docs.docker.com/get-started/",
             ("docker",),"tutorial"),
    Resource("Kubernetes Basics","Kubernetes","https://kubernetes.io/docs/tutorials/kubernetes-basics/",
             ("kubernetes",),"tutorial"),
    Resource("FastAPI Tutorial","FastAPI","https://fastapi.tiangolo.com/tutorial/",
             ("fastapi","rest_api"),"tutorial"),
    Resource("PyTorch Tutorials","PyTorch","https://docs.pytorch.org/tutorials/",
             ("pytorch","deep_learning"),"tutorial"),
)

def recommend(gaps: SkillMatch) -> tuple[list[tuple[Resource,tuple[str,...]]],list[str]]:
    """Rank by number of uncovered skill mentions; no automatic enrollment."""
    remaining = set(gaps.missing)
    results = []
    while remaining:
        available = [(r,tuple(sorted(remaining & set(r.skills)))) for r in CATALOG]
        resource,covered = max(available,key=lambda pair:len(pair[1]))
        if not covered:
            break
        results.append((resource,covered))
        remaining.difference_update(covered)
    return results,sorted(remaining)
