#!/usr/bin/env python3
"""
Простой проверяющий домены email-адресов скрипт.

Зависимости: стандартная библиотека и dnspython.
Установка dnspython: `pip install dnspython`
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional

try:
    import dns.exception
    import dns.resolver
except ImportError:
    print(
        "Не удалось импортировать dnspython. Установите пакет: pip install dnspython",
        file=sys.stderr,
    )
    sys.exit(1)


# Легко заменяемый пример списка email-адресов.
DEFAULT_EMAILS: List[str] = [
    "info@gmail.com",  # домен с MX
    "contact@yahoo.com",  # домен с MX
    "status@httpbin.org",  # домен существует, MX-записей нет
    "nobody@nonexistent-domain-1234.tld",  # заведомо несуществующий домен
    "broken-email-without-at-sign",  # некорректный адрес
]


class StatusText:
    VALID_DOMAIN = "домен валиден"
    NO_DOMAIN = "домен отсутствует"
    BAD_MX = "MX-записи отсутствуют или некорректны"


@dataclass
class CheckResult:
    email: str
    domain: Optional[str]
    status: str
    note: Optional[str] = None


def load_emails(path: Optional[str]) -> List[str]:
    if path is None:
        return DEFAULT_EMAILS

    file_path = Path(path)
    if not file_path.exists():
        print(f"Файл не найден: {file_path}", file=sys.stderr)
        sys.exit(1)
    try:
        content = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Не удалось прочитать файл {file_path}: {exc}", file=sys.stderr)
        sys.exit(1)

    return [line.strip() for line in content.splitlines() if line.strip()]


def parse_email(email: str) -> Optional[str]:
    """Возвращает домен или None, если адрес некорректен."""
    trimmed = email.strip()
    if not trimmed or "@" not in trimmed:
        return None

    local_part, _, domain_part = trimmed.rpartition("@")
    domain = domain_part.strip().rstrip(".").lower()
    if not local_part or not domain:
        return None
    return domain


def build_resolver(timeout: float, lifetime: float) -> dns.resolver.Resolver:
    resolver = dns.resolver.Resolver(configure=True)
    resolver.timeout = timeout
    resolver.lifetime = lifetime
    return resolver


def domain_exists(domain: str, resolver: dns.resolver.Resolver) -> bool:
    """Считаем домен существующим, если есть ответ A/AAAA/MX без NXDOMAIN."""
    for rtype in ("A", "AAAA", "MX"):
        try:
            answer = resolver.resolve(domain, rtype, raise_on_no_answer=False)
            if answer.rrset:
                return True
        except dns.resolver.NXDOMAIN:
            return False
        except dns.resolver.NoNameservers:
            return False
        except dns.exception.Timeout:
            continue
        except dns.exception.DNSException:
            continue
    return False


def mx_records_present(domain: str, resolver: dns.resolver.Resolver) -> bool:
    try:
        answer = resolver.resolve(domain, "MX", raise_on_no_answer=False)
        return bool(answer.rrset)
    except dns.resolver.NXDOMAIN:
        return False
    except dns.resolver.NoNameservers:
        return False
    except dns.exception.DNSException:
        return False


def check_email(email: str, resolver: dns.resolver.Resolver) -> Optional[CheckResult]:
    cleaned = email.strip()
    if not cleaned:
        return None

    domain = parse_email(cleaned)
    if domain is None:
        return CheckResult(
            email=cleaned, domain=None, status=StatusText.NO_DOMAIN, note="некорректный адрес"
        )

    if not domain_exists(domain, resolver):
        return CheckResult(email=cleaned, domain=domain, status=StatusText.NO_DOMAIN)

    if mx_records_present(domain, resolver):
        return CheckResult(email=cleaned, domain=domain, status=StatusText.VALID_DOMAIN)

    return CheckResult(
        email=cleaned, domain=domain, status=StatusText.BAD_MX, note="ответ MX отсутствует"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Проверка доменов email-адресов: существование домена и наличие MX-записей. "
            "Если путь к файлу не указан, используется встроенный пример."
        )
    )
    parser.add_argument(
        "emails_file",
        nargs="?",
        help="Путь к файлу с email-адресами (по одному в строке).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Вывести результат в JSON.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=2.0,
        help="Таймаут одного DNS-запроса в секундах (по умолчанию 2.0).",
    )
    parser.add_argument(
        "--lifetime",
        type=float,
        default=5.0,
        help="Максимальное время на весь DNS-запрос (по умолчанию 5.0).",
    )
    return parser.parse_args()


def format_text_result(results: Iterable[CheckResult]) -> None:
    for result in results:
        if result is None:
            continue
        note = f" ({result.note})" if result.note else ""
        domain_info = f" [{result.domain}]" if result.domain else ""
        print(f"{result.email}{domain_info} — {result.status}{note}")


def format_json_result(results: Iterable[CheckResult]) -> None:
    payload = [
        {
            "email": res.email,
            "domain": res.domain,
            "status": res.status,
            **({"note": res.note} if res.note else {}),
        }
        for res in results
        if res is not None
    ]
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main() -> None:
    args = parse_args()
    emails = load_emails(args.emails_file)
    resolver = build_resolver(timeout=args.timeout, lifetime=args.lifetime)

    results: List[CheckResult] = []
    for email in emails:
        result = check_email(email, resolver)
        if result is not None:
            results.append(result)

    if args.json:
        format_json_result(results)
    else:
        format_text_result(results)


if __name__ == "__main__":
    main()
