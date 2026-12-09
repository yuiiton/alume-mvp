"""Modelo e seleção do período letivo vigente a partir de /api/ensino/periodos/."""

from dataclasses import dataclass

from app.integrations.suap.mapper import Periodo


@dataclass(frozen=True)
class Period:
    year: int
    number: int  # 1 ou 2
    id: int | None = None

    @property
    def code(self) -> str:
        """Formato `AAAA.P` (ex.: `2026.2`), exigido por disciplinas e diários."""
        return f"{self.year}.{self.number}"

    @property
    def disciplines_code(self) -> str:
        """Formato exigido por GET /api/ensino/disciplinas/{semestre}/ — texto `AAAA.P`."""
        return self.code

    @property
    def diaries_code(self) -> str:
        """Formato exigido por GET /api/ensino/diarios/{semestre}/ — texto `AAAA.P`."""
        return self.code


def parse_period(semestre: str, period_id: int | None = None) -> Period:
    """Converte `"2026.2"` em `Period(year=2026, number=2, id=...)`."""
    parts = semestre.strip().split(".")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError(f"Formato de semestre inválido: {semestre!r}")
    return Period(year=int(parts[0]), number=int(parts[1]), id=period_id)


def select_current_period(periods: list[Periodo]) -> Period | None:
    """Seleciona o período letivo vigente a partir da lista de /api/ensino/periodos/.

    No SUAP o primeiro elemento de `results` é o período vigente; ao percorrer todas
    as páginas (`next`), escolher o maior `(year, number)` garante o período mais atual.
    """
    parsed: list[Period] = []
    for item in periods:
        try:
            parsed.append(parse_period(item.semestre, period_id=item.id))
        except ValueError:
            continue
    if not parsed:
        return None
    return max(parsed, key=lambda p: (p.year, p.number))
