import math
from typing import Dict, Optional


class KworbEstimator:
    """
    Estime le nombre de streams à partir d'un RANG dans un pays donné,
    en se basant sur une approximation des points Kworb + un facteur de conversion.

    - Chaque pays appartient à un "tier" (taille du marché)
    - Chaque tier a un nombre de points maximal pour le #1
    - La décroissance des points suit une courbe logarithmique en fonction du rang
    """

    def __init__(
            self,
            tiers: Optional[Dict[str, int]] = None,
            base_points: Optional[Dict[int, float]] = None,
            stream_multiplier: float = 250.0,
    ) -> None:
        # Tiers par défaut basés sur ton script initial
        self.tiers: Dict[str, int] = tiers or {
            "US": 1,
            "UK": 1,
            "JP": 1,
            "DE": 1,
            "CA": 2,
            "FR": 2,
            "IT": 2,
            "KR": 2,
            "MX": 2,
            "RU": 2,
            "TH": 2,
            "AU": 2,
            "BR": 3,
            "ES": 3,
            "IN": 3,
            "NL": 3,
            "TR": 3,
            "ZA": 3,
            "CN": 3,
            "BE": 3,
            "CH": 3,
            "ID": 3,
            "VN": 4,
            "PH": 4,
            "UA": 4,
            "AR": 4,
            "EG": 4,
            "GR": 4,
            "SA": 4,
            "PT": 4,
            "PL": 4,
            "MY": 4,
        }

        # Points max pour le #1 par tier
        self.base_points: Dict[int, float] = base_points or {
            1: 1500.0,
            2: 1000.0,
            3: 500.0,
            4: 150.0,
        }

        # Combien de streams par point Kworb (facteur ajustable)
        self.stream_multiplier: float = stream_multiplier

    def _calculate_decay(self, rank: int) -> float:
        """
        Courbe de décroissance log :
        - Rank 1 = 100%
        - Rank 10 ≈ 85%
        - Rank 100 ≈ 1%
        """
        if rank <= 0:
            return 0.0
        if rank == 1:
            return 1.0

        try:
            decay = 1.0 - (math.log(rank) / math.log(150))
        except ValueError:
            # En cas de valeur bizarre
            return 0.01

        return max(decay, 0.01)

    def _sanitize_rank(self, raw_rank) -> Optional[int]:
        """
        Nettoie une valeur de rang venant du CSV et renvoie un int ou None.
        Gère les NaN, strings avec virgules, espaces, etc.
        """
        if raw_rank is None:
            return None

        s = str(raw_rank).strip()
        if not s:
            return None

        # Exemple : "1", " 10", "5 " → 1,10,5
        # Si jamais tu avais des trucs type "1,000" on pourrait gérer ici
        try:
            # kworb met déjà des positions simples, on se contente d'un int
            rank = int(float(s.replace(",", "").replace(" ", "")))
        except Exception:
            return None

        return rank if rank > 0 else None

    def get_estimated_streams(self, country_code: str, raw_rank) -> int:
        """
        Transforme un RANG brut (str/int/float) en streams estimés pour un pays.

        :param country_code: Code pays (US, FR, DE, etc.)
        :param raw_rank: valeur telle que lue dans le CSV (peut être str, float, etc.)
        :return: streams estimés (int >= 0)
        """
        rank = self._sanitize_rank(raw_rank)
        if rank is None:
            return 0

        tier = self.tiers.get(country_code, 4)  # Tier 4 par défaut
        max_pts = self.base_points.get(tier, 150.0)

        coeff = self._calculate_decay(rank)
        kworb_points = max_pts * coeff

        estimated_streams = kworb_points * self.stream_multiplier
        return int(max(0, estimated_streams))
