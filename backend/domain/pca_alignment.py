import itertools
import threading

import numpy as np
from sklearn.decomposition import PCA

from domain.fiducials import CORNERS

# Fitting the reference model costs far more than scoring a capture, and a
# frozen reference never changes.  Keep the fit for each (shot, freeze) pair.
_cache = {}
_lock = threading.Lock()


def _fit(references, permitted, cache_key):
    with _lock:
        cached = _cache.get(cache_key)
    if cached is not None:
        return cached
    reference = np.asarray(references)
    model = PCA(n_components=2, svd_solver="full").fit(reference)
    reference_residual = reference - model.inverse_transform(model.transform(reference))
    reference_rmse = np.sqrt(np.mean(reference_residual ** 2, axis=1))
    # The 0.3 px screening floor in the native scan becomes 0.1 * permitted
    # for any scan, since permitted travel doubles with the resolution.
    floor = 0.1 * float(permitted)
    cutoff = max(floor, float(np.quantile(reference_rmse, 0.9)) * 1.5)
    fitted = (model, cutoff)
    with _lock:
        if len(_cache) > 64:
            _cache.clear()
        _cache[cache_key] = fitted
    return fitted


def _spread(offsets):
    """Distance of each corner from the motion the other corners agree on."""
    mean = offsets.mean(axis=0)
    return np.linalg.norm(offsets - mean, axis=1)


def _attribute(offsets, cutoff):
    """Name the corners that cannot be explained by a common sheet motion.

    Every set of corners is tried from smallest to largest: the corners left
    out must all sit within `cutoff` of their common translation.  The first
    (smallest) set that explains the rest names the warped corners; ties are
    settled by the peeling order, so the corner that continues the next
    frame's contour is named before the one whose paint is dry.
    """
    limit = float(cutoff) * np.sqrt(2.0)
    order = {corner: index for index, corner in enumerate(CORNERS)}
    for size in range(0, len(CORNERS)):
        candidates = []
        for subset in itertools.combinations(range(len(CORNERS)), size):
            rest = [index for index in range(len(CORNERS)) if index not in subset]
            if len(rest) < 2:
                continue
            if np.all(_spread(offsets[rest]) <= limit):
                candidates.append(subset)
        if candidates:
            chosen = min(candidates, key=lambda subset: tuple(order[CORNERS[i]] for i in subset))
            return [CORNERS[i] for i in chosen]
    return [corner for corner in CORNERS]


def score(references, sample, permitted, *, cache_key=None):
    """Learn two correlated drift axes and score local unmodeled motion.

    Every quantity compared against a tolerance is expressed relative to the
    shot's permitted travel, so a capture and its reference scanned at twice
    the resolution (readings and permitted travel both doubled) receives the
    same verdict as the original scan.
    """
    if cache_key is None:
        cache_key = ("anonymous", id(references), len(references), float(permitted))
    model, cutoff = _fit(references, permitted, cache_key)
    test = np.asarray([sample])
    reconstructed = model.inverse_transform(model.transform(test))
    error = (test - reconstructed).reshape(4, 2)
    residual = float(np.sqrt(np.mean(error ** 2)))
    adjustment = float(np.abs(reconstructed).max())
    corner_norm = np.linalg.norm(error, axis=1)
    worst = CORNERS[int(np.argmax(corner_norm))]
    cause = "in_tolerance"
    warped = []
    if residual > cutoff:
        cause = "local_warp"
        warped = _attribute(np.asarray(sample).reshape(4, 2), cutoff) or [worst]
    elif adjustment > permitted:
        cause = "travel_too_large"
        # The whole sheet has shifted past the permitted travel; every corner
        # is lifted again.
        warped = list(CORNERS)
    return {
        "residual_px": residual,
        "residual_limit_px": cutoff,
        "adjustment_px": adjustment,
        "principal_variance": min(1.0, float(model.explained_variance_ratio_.sum())),
        "cause": cause,
        "worst_corner": worst,
        "warped_corners": warped,
    }
