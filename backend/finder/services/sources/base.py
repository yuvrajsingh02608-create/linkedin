from abc import ABC, abstractmethod


class CandidateSource(ABC):
    """Abstract base class for pluggable candidate sources."""

    @abstractmethod
    def search(self, title: str, skills: list[str], country: str) -> list[dict]:
        """
        Search for candidates matching the job title, skills, and country.

        Must return a list of dicts, each containing:
            - name (str)
            - profile_url (str)
            - headline (str)
            - skills (list[str])
        """
        raise NotImplementedError
