"""Identify declared dependencies and retain the manifest as their evidence."""
import json
import re
import tomllib
from pathlib import PurePosixPath
from xml.etree import ElementTree

MANIFESTS = {"package.json", "requirements.txt", "pyproject.toml", "pom.xml",
             "build.gradle", "build.gradle.kts", "Cargo.toml", "composer.json"}
PACKAGES = {
    "react":"React", "vue":"Vue", "next":"Next.js", "express":"Express",
    "pg":"PostgreSQL", "postgresql":"PostgreSQL", "psycopg":"PostgreSQL",
    "psycopg2":"PostgreSQL", "psycopg2-binary":"PostgreSQL", "asyncpg":"PostgreSQL",
    "@supabase/supabase-js":"Supabase", "fastapi":"FastAPI", "django":"Django",
    "flask":"Flask", "numpy":"NumPy", "pandas":"pandas", "mongoose":"Mongoose",
    "typescript":"TypeScript", "tailwindcss":"Tailwind CSS", "stripe":"Stripe",
}

def dependencies(path, raw):
    name=PurePosixPath(path).name
    packages=[]
    try:
        if name in {"package.json","composer.json"}:
            data=json.loads(raw)
            packages=list(data.get("dependencies" if name=="package.json" else "require",{}))
        elif name=="Cargo.toml":
            packages=list(tomllib.loads(raw).get("dependencies",{}))
        elif name in {"requirements.txt","pyproject.toml"}:
            if name=="pyproject.toml":
                data=tomllib.loads(raw)
                lines=data.get("project",{}).get("dependencies",[])
                lines=[*lines,*data.get("tool",{}).get("poetry",{}).get("dependencies",{})]
            else:
                lines=raw.splitlines()
            for line in lines:
                match=re.match(r"^([\w.-]+)(?=\s|$|[<=>!~;\[])",line.strip())
                if match and not match[1].startswith("-"):packages.append(match[1])
        elif name=="pom.xml":
            root=ElementTree.fromstring(raw)
            for dep in root.findall("./{*}dependencies/{*}dependency")+root.findall("./{*}parent"):
                if dep.findtext("{*}scope")=="test":continue
                group=dep.findtext("{*}groupId","")
                artifact=dep.findtext("{*}artifactId","")
                if artifact:packages.append("Spring Boot" if group=="org.springframework.boot" else artifact)
        elif name.startswith("build.gradle"):
            for group,artifact in re.findall(r"""(?m)^\s*(?:implementation|api|runtimeOnly|compileOnly)\s*\(?\s*["']([^:"']+):([^:"']+)""",raw):
                packages.append("Spring Boot" if group=="org.springframework.boot" else artifact)
    except (ValueError, TypeError, AttributeError, ElementTree.ParseError):
        return []
    return [PACKAGES.get(pkg.lower(),pkg) for pkg in packages if isinstance(pkg,str)]
