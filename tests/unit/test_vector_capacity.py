import pytest

from scripts.vector_capacity import estimate_capacity


def test_estimate_capacity_for_default_dimensions():
    result = estimate_capacity(chunks=2604)

    assert result["chunks"] == 2604
    assert result["dimensions"] == 768
    assert result["bytes_per_dimension"] == 4
    assert result["total_bytes"] == 2604 * 768 * 4
    assert result["total_mb"] == pytest.approx(7.6294, rel=1e-4)


def test_estimate_capacity_for_empty_corpus():
    result = estimate_capacity(chunks=0)

    assert result["total_bytes"] == 0
    assert result["total_mb"] == 0
    assert result["total_gb"] == 0


def test_estimate_capacity_with_custom_dimensions():
    result = estimate_capacity(
        chunks=10,
        dimensions=3,
        bytes_per_dimension=2,
    )

    assert result["total_bytes"] == 60
    assert result["total_mb"] == pytest.approx(60 / (1024**2))
    assert result["total_gb"] == pytest.approx(60 / (1024**3))


@pytest.mark.parametrize("chunks", [-1, -100])
def test_estimate_capacity_rejects_negative_chunks(chunks):
    with pytest.raises(ValueError, match="chunks cannot be negative"):
        estimate_capacity(chunks=chunks)


@pytest.mark.parametrize("dimensions", [0, -1])
def test_estimate_capacity_rejects_invalid_dimensions(dimensions):
    with pytest.raises(ValueError, match="dimensions must be positive"):
        estimate_capacity(chunks=10, dimensions=dimensions)


@pytest.mark.parametrize("bytes_per_dimension", [0, -1])
def test_estimate_capacity_rejects_invalid_bytes_per_dimension(
    bytes_per_dimension,
):
    with pytest.raises(ValueError, match="bytes_per_dimension must be positive"):
        estimate_capacity(
            chunks=10,
            bytes_per_dimension=bytes_per_dimension,
        )
