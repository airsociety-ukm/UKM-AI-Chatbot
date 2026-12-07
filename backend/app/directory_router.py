import json
import re
from pathlib import Path
from typing import FrozenSet, List, Optional, Pattern, Tuple
from app.config import settings, BACKEND_DIR
from app.models import DepartmentInfo

WORD_PATTERN = re.compile(r"\b\w+\b")
SIMPLE_WORD_PATTERN = re.compile(r"^\w+$")


class DirectoryRouter:
    """
    Smart router that checks user queries against a pre-indexed JSON department directory.
    Triggered when RAG vector search has insufficient context or answers cannot be verified.
    """

    def __init__(self, directory_file_path: Optional[str] = None):
        raw_path = Path(directory_file_path or settings.DIRECTORY_PATH)
        self.directory_path = raw_path if raw_path.is_absolute() else (BACKEND_DIR / raw_path).resolve()
        self.directory_data: dict = {}
        self._indexed_departments: List[
            Tuple[str, dict, FrozenSet[str], FrozenSet[str], Tuple[str, ...], Tuple[Pattern[str], ...]]
        ] = []
        self.load_directory()

    def _rebuild_index(self) -> None:
        departments = self.directory_data.get("departments", {})
        indexed = []
        for dept_id, data in departments.items():
            name_tokens = frozenset(
                tok for tok in WORD_PATTERN.findall(data.get("name", "").lower()) if len(tok) > 3
            )
            word_kws = set()
            phrase_kws = []
            pattern_kws = []
            for kw in data.get("keywords", []):
                kw_lower = kw.lower().strip()
                if not kw_lower:
                    continue
                if " " in kw_lower:
                    phrase_kws.append(kw_lower)
                elif SIMPLE_WORD_PATTERN.match(kw_lower):
                    word_kws.add(kw_lower)
                else:
                    pattern_kws.append(re.compile(r"\b" + re.escape(kw_lower) + r"\b"))
            indexed.append(
                (
                    dept_id,
                    data,
                    name_tokens,
                    frozenset(word_kws),
                    tuple(phrase_kws),
                    tuple(pattern_kws),
                )
            )
        self._indexed_departments = indexed

    def load_directory(self) -> None:
        if self.directory_path.exists():
            try:
                with open(self.directory_path, "r", encoding="utf-8") as f:
                    self.directory_data = json.load(f)
            except Exception as e:
                print(f"Warning: Failed to load directory JSON from {self.directory_path}: {e}")
                self.directory_data = {"departments": {}}
        else:
            print(f"Warning: Directory JSON not found at {self.directory_path}")
            self.directory_data = {"departments": {}}
        self._rebuild_index()

    def match_department(self, query: str) -> Optional[Tuple[str, dict]]:
        """
        Matches user query against pre-indexed departments in O(|Q| + D) time.
        Returns (dept_id, dept_dict) or None if no match.
        """
        if not self._indexed_departments:
            return None

        clean_query = query.lower().strip()
        tokens = set(WORD_PATTERN.findall(clean_query))

        best_dept_id = None
        best_score = 0
        best_dept_data = None

        for dept_id, data, name_tokens, word_kws, phrase_kws, pattern_kws in self._indexed_departments:
            score = 0
            if dept_id in clean_query:
                score += 4

            if name_tokens:
                score += 2 * len(name_tokens & tokens)

            if word_kws:
                score += 2 * len(word_kws & tokens)

            for phrase in phrase_kws:
                if phrase in clean_query:
                    score += 3

            for pat in pattern_kws:
                if pat.search(clean_query):
                    score += 2

            if score > best_score and score >= 2:
                best_score = score
                best_dept_id = dept_id
                best_dept_data = data

        if best_dept_id and best_dept_data:
            return best_dept_id, best_dept_data
        return None

    @staticmethod
    def to_department_info(dept_id: str, data: dict) -> DepartmentInfo:
        return DepartmentInfo(
            id=dept_id,
            name=data.get("name", "Relevant Department"),
            location=data.get("location", "Campus Office"),
            email=data.get("email"),
            phone=data.get("phone"),
            hours=data.get("hours"),
        )

    def route_query(
        self, query: str, precomputed_match: Optional[Tuple[str, dict]] = None
    ) -> Tuple[str, Optional[DepartmentInfo]]:
        """
        Executes smart routing for unanswerable queries.
        Returns (polite_fallback_message, department_info_or_none).
        """
        match = precomputed_match if precomputed_match is not None else self.match_department(query)
        if match:
            dept_id, data = match
            dept_info = self.to_department_info(dept_id, data)

            fallback_text = (
                f"I don't have the exact details for that in my university records, "
                f"but please visit the **{dept_info.name}** ({dept_info.location}) for further assistance."
            )

            contact_details = []
            if dept_info.email:
                contact_details.append(f"Email: {dept_info.email}")
            if dept_info.phone:
                contact_details.append(f"Phone: {dept_info.phone}")
            if dept_info.hours:
                contact_details.append(f"Office Hours: {dept_info.hours}")

            if contact_details:
                fallback_text += "\n\n**Contact & Office Details:**\n" + "\n".join(f"- {d}" for d in contact_details)

            return fallback_text, dept_info

        default_fb = self.directory_data.get("default_fallback", {})
        default_name = default_fb.get("name", "UKM Information & Student Facilitation Desk")
        default_loc = default_fb.get("location", "Main Campus, Rajana Road, Kamalia")
        default_email = default_fb.get("email", "info@ukm.edu.pk")
        default_phone = default_fb.get("phone", "0321-2274792 / (046) 3411191")

        fallback_text = (
            f"I don't have that specific information in my official university database. "
            f"Please check the student portal or visit the **{default_name}** ({default_loc}) "
            f"or reach out via email at {default_email}."
        )

        default_info = DepartmentInfo(
            id="general_helpdesk",
            name=default_name,
            location=default_loc,
            email=default_email,
            phone=default_phone,
            hours=default_fb.get("hours", "Mon-Fri, 8:00 AM - 6:00 PM"),
        )
        return fallback_text, default_info


directory_router = DirectoryRouter()
