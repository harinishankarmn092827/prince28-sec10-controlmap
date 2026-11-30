"""Unit tests for document chunking strategies (Day 11)."""

import pytest

from controlmap.ingest.chunk import (
    Block,
    Piece,
    chunk_fixed,
    chunk_pages,
    merge_tiny,
    section_units,
    split_blocks,
    split_long,
    split_rows,
    to_blocks,
    tokens,
)


def test_tokens_calculation():
    """Character-to-token count is max(1, len // 4)."""
    assert tokens("") == 1
    assert tokens("abcd") == 1
    assert tokens("abcdefgh") == 2
    assert tokens("a" * 16) == 4


def test_piece_properties():
    """Piece exposes calculated tokens and sha256 properties."""
    piece = Piece(
        ordinal=0,
        kind="text",
        text="Sample chunk of text.",
        page_no=1,
        page_end=1,
        headings=["Intro"],
    )
    assert piece.tokens == max(1, len("Sample chunk of text.") // 4)
    assert len(piece.sha256) == 64


def test_chunk_fixed_overlap_error():
    """Fixed chunking raises ValueError if overlap >= max_tokens."""
    pages = [(1, "Some content for testing.", [])]
    with pytest.raises(ValueError, match="overlap must be smaller"):
        chunk_fixed(pages, max_tokens=100, overlap=100)

    with pytest.raises(ValueError, match="overlap must be smaller"):
        chunk_fixed(pages, max_tokens=100, overlap=120)


def test_chunk_fixed_no_word_cut():
    """Fixed strategy does not cut words in the middle."""
    text = "alpha beta gamma delta epsilon zeta eta theta iota kappa"
    pages = [(1, text, ["Section 1"])]
    pieces = chunk_fixed(pages, max_tokens=8, overlap=2)
    assert len(pieces) >= 2
    for p in pieces:
        # Each piece must consist of whole words, not partial words
        words = p.text.split()
        assert all(w in text.split() for w in words), f"Cut inside a word: {p.text}"


def test_chunk_fixed_page_numbers():
    """Fixed chunking tracks starting and ending page numbers."""
    pages = [
        (1, "Page one text content here.", ["Doc"]),
        (2, "Page two continues the discussion.", ["Doc"]),
    ]
    pieces = chunk_fixed(pages, max_tokens=50, overlap=5)
    assert len(pieces) >= 1
    assert pieces[0].page_no == 1


def test_chunk_fixed_headings_tracking():
    """Fixed chunking remembers the active section heading path."""
    pages = [
        (
            1,
            "## Overview\n"
            + "intro words here. " * 10
            + "\n## Details\n"
            + "detail words here. " * 10,
            [],
        )
    ]
    pieces = chunk_fixed(pages, max_tokens=15, overlap=2)
    assert any("Overview" in p.headings for p in pieces)
    assert any("Details" in p.headings for p in pieces)


def test_chunk_fixed_empty_pages():
    """Fixed chunking handles empty page lists and empty text."""
    assert chunk_fixed([]) == []
    assert chunk_fixed([(1, "", [])]) == []


def test_split_blocks_labels_kinds():
    """split_blocks labels headings, tables, lists, code, and text."""
    text = (
        "# Heading One\n\n"
        "A regular paragraph of text.\n\n"
        "- Item 1\n"
        "- Item 2\n\n"
        "| Col1 | Col2 |\n"
        "| --- | --- |\n"
        "| Val1 | Val2 |\n"
    )
    blocks, in_code = split_blocks(text)
    assert not in_code
    kinds = [k for k, _ in blocks]
    assert "heading" in kinds
    assert "text" in kinds
    assert "list" in kinds
    assert "table" in kinds


def test_split_blocks_code_fence():
    """Code fences keep lines inside code blocks together."""
    text = "Intro\n```python\nx = 1\ny = 2\n```\nOutro"
    blocks, in_code = split_blocks(text)
    assert not in_code
    code_blocks = [t for k, t in blocks if k == "code"]
    assert len(code_blocks) == 1
    assert "x = 1" in code_blocks[0]
    assert "y = 2" in code_blocks[0]


def test_to_blocks_heading_hierarchy():
    """to_blocks updates the heading path as headings appear."""
    pages = [
        (1, "# Top\nIntro paragraph.\n## Sub\nSub paragraph.", ["Root"]),
    ]
    blocks = to_blocks(pages)
    assert len(blocks) == 2
    assert blocks[0].headings == ["Top"]
    assert blocks[1].headings == ["Top", "Sub"]


def test_split_long_paragraph():
    """split_long packs whole sentences and breaks huge sentences."""
    para = (
        "This is the first sentence. "
        "This is the second sentence. "
        "This is the third sentence that goes on and on."
    )
    parts = split_long(para, max_tokens=10)
    assert len(parts) >= 2
    for part in parts:
        assert len(part) <= 10 * 4 + 40


def test_split_rows_tables_repeats_header():
    """split_rows on tables cuts rows and repeats headers on each split."""
    table_text = (
        "| H1 | H2 |\n| --- | --- |\n| R1C1 | R1C2 |\n| R2C1 | R2C2 |\n| R3C1 | R3C2 |"
    )
    block = Block(kind="table", text=table_text, page_no=1, headings=[])
    parts = split_rows(block, max_tokens=8)
    if len(parts) > 1:
        for part in parts:
            assert "| H1 | H2 |" in part


def test_split_rows_lists():
    """split_rows on lists cuts between items."""
    list_text = "\n".join(f"- List item number {i}" for i in range(20))
    block = Block(kind="list", text=list_text, page_no=1, headings=[])
    parts = split_rows(block, max_tokens=15)
    assert len(parts) >= 2


def test_section_units_packing():
    """section_units packs blocks of one section up to max_tokens."""
    blocks = [
        Block(kind="text", text="Block one text.", page_no=1, headings=[]),
        Block(kind="text", text="Block two text.", page_no=1, headings=[]),
    ]
    units = section_units(blocks, max_tokens=100)
    assert len(units) == 1
    assert "Block one text." in units[0][1]
    assert "Block two text." in units[0][1]


def test_merge_tiny_combines_small_blocks():
    """merge_tiny joins units under MIN_TOKENS (40 tokens) with neighbours."""
    units = [
        ("text", "Short 1.", 1, 1),
        ("text", "Short 2.", 1, 1),
    ]
    merged = merge_tiny(units, max_tokens=400)
    assert len(merged) == 1
    assert "Short 1.\n\nShort 2." in merged[0][1]


def test_chunk_pages_strategy_dispatch():
    """chunk_pages dispatches to fixed and structure, and rejects unknown."""
    pages = [
        (
            1,
            "# Security\nAccess control must be enforced.\n" * 5,
            ["Policy"],
        )
    ]
    fixed_pieces = chunk_pages(pages, strategy="fixed", max_tokens=100, overlap=20)
    assert len(fixed_pieces) > 0

    struct_pieces = chunk_pages(pages, strategy="structure", max_tokens=100)
    assert len(struct_pieces) > 0

    with pytest.raises(ValueError, match="unknown strategy"):
        chunk_pages(pages, strategy="semantic")
