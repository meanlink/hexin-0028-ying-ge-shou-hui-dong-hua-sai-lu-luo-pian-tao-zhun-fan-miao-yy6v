import numpy as np
from sklearn.decomposition import PCA

from domain.fiducials import CORNERS


def score(references, sample, permitted):
    """Learn two correlated drift axes and score local unmodeled motion."""
    reference = np.asarray(references)
    test = np.asarray([sample])
    model = PCA(n_components=2, svd_solver="full").fit(reference)
    reference_residual = reference - model.inverse_transform(model.transform(reference))
    reference_rmse = np.sqrt(np.mean(reference_residual ** 2, axis=1))
    cutoff = max(0.3, float(np.quantile(reference_rmse, 0.9)) * 1.5)
    reconstructed = model.inverse_transform(model.transform(test))
    error = (test - reconstructed).reshape(4, 2)
    residual = float(np.sqrt(np.mean(error ** 2)))
    adjustment = float(np.abs(reconstructed).max())
    cause = "in_tolerance"
    if residual > cutoff:
        cause = "local_warp"
    elif adjustment > permitted:
        cause = "travel_too_large"
    return {
        "residual_px": residual,
        "residual_limit_px": cutoff,
        "adjustment_px": adjustment,
        "principal_variance": min(1.0, float(model.explained_variance_ratio_.sum())),
        "cause": cause,
        "worst_corner": CORNERS[int(np.argmax(np.linalg.norm(error, axis=1)))],
    }
