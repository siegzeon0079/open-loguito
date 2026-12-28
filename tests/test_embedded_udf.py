"""Tests for embedded UDF sub-diagram extraction and click-to-jump drill-down."""

from open_zba.fbd_to_st import lower_diagram_to_st
from open_zba.javaser import JSerObject
from open_zba.model import BlockNode, Diagram, ProjectDossier
from open_zba.parser_lsc import _extract_embedded_udf_diagrams
from open_zba.render_html import render_html_dossier
from open_zba.render_il import render_diagram_il
from open_zba.render_svg import render_fbd_svg


def _jobj(class_name: str, fields: dict) -> JSerObject:
    return JSerObject(class_name=class_name, fields=fields)


def _make_synthetic_udf(name: str, *, include_children: bool = True) -> JSerObject:
    if not include_children:
        return _jobj(
            "DE.siemens.ad.udf.UDFBlock",
            {
                "identifier": name,
                "fInDeputies": [],
                "fOutDeputies": [],
                "children": [],
                "encryptedPassword": "SECRET_HASH_SHOULD_NEVER_LEAK",
                "udfFilePath": "/secret/path/to/udf.lma",
            },
        )

    dep_in1 = _jobj(
        "DE.siemens.ad.logo.model.DeputyBlock",
        {"fUserDefinedName": "Enable", "fIsInputType": True, "fOutConnectors": []},
    )
    dep_in2 = _jobj(
        "DE.siemens.ad.logo.model.DeputyBlock",
        {"fUserDefinedName": "Sensor", "fIsInputType": True, "fOutConnectors": []},
    )
    dep_out = _jobj(
        "DE.siemens.ad.logo.model.DeputyBlock",
        {"fUserDefinedName": "Trip", "fIsInputType": False, "fInConnectors": []},
    )
    out_conn_in1 = _jobj("DE.siemens.ad.logo.model.BinaryOutBlockConnector", {"fOwner": dep_in1, "fConnectorName": "Q"})
    out_conn_in2 = _jobj("DE.siemens.ad.logo.model.BinaryOutBlockConnector", {"fOwner": dep_in2, "fConnectorName": "Q"})
    and_blk = _jobj(
        "DE.siemens.ad.logo.model.AndBlock",
        {
            "fBlockNumberPrefix": "B",
            "fBlockNumber": 1,
            "fUserDefinedName": "Gate1",
            "fInConnectors": [
                _jobj(
                    "DE.siemens.ad.logo.model.BinaryInBlockConnector",
                    {"fConnectorName": "I1", "fNegated": False, "fPreviousConnector": out_conn_in1},
                ),
                _jobj(
                    "DE.siemens.ad.logo.model.BinaryInBlockConnector",
                    {"fConnectorName": "I2", "fNegated": True, "fPreviousConnector": out_conn_in2},
                ),
            ],
        },
    )
    out_conn_and = _jobj("DE.siemens.ad.logo.model.BinaryOutBlockConnector", {"fOwner": and_blk, "fConnectorName": "Q"})
    dep_out.fields["fInConnectors"] = [
        _jobj(
            "DE.siemens.ad.logo.model.BinaryInBlockConnector",
            {"fConnectorName": "I1", "fNegated": False, "fPreviousConnector": out_conn_and},
        )
    ]
    return _jobj(
        "DE.siemens.ad.udf.UDFBlock",
        {
            "identifier": name,
            "fInDeputies": [dep_in1, dep_in2],
            "fOutDeputies": [dep_out],
            "children": [and_blk],
            "encryptedPassword": "SECRET_HASH_SHOULD_NEVER_LEAK",
            "udfFilePath": "/secret/path/to/udf.lma",
        },
    )


def test_embedded_udf_extraction_deduplicates_and_renders():
    parent = Diagram(
        kind="fbd",
        name="Main",
        blocks=[
            BlockNode(id="U001", opcode="UDF", name="InterlockA"),
            BlockNode(id="U002", opcode="UDF", name="InterlockA"),
            BlockNode(id="U003", opcode="UDF", name="BlackBox"),
        ],
    )
    dossier = ProjectDossier(path="synthetic.lsc", format_id="lsc", diagrams=[parent])
    block_objs = [
        ("U001", _make_synthetic_udf("InterlockA", include_children=True)),
        ("U002", _make_synthetic_udf("InterlockA", include_children=True)),
        ("U003", _make_synthetic_udf("BlackBox", include_children=False)),
    ]

    _extract_embedded_udf_diagrams(block_objs, parent, dossier)

    # Deduplicated: Main + 1 extracted UDF (BlackBox kept without empty sub-diagram)
    assert len(dossier.diagrams) == 2
    udf_diag = dossier.diagrams[1]
    assert udf_diag.kind == "udf"
    assert udf_diag.name == "InterlockA"
    assert len(udf_diag.blocks) == 4  # IN1, IN2, B001, OUT1
    assert len(udf_diag.connections) == 3

    # Both instances link to the same extracted sub-diagram; BlackBox has no link
    assert parent.blocks[0].params.get("udf_diagram") == "InterlockA"
    assert parent.blocks[1].params.get("udf_diagram") == "InterlockA"
    assert "udf_diagram" not in parent.blocks[2].params

    # No secrets or repr leaks in extracted UDF diagram
    serialized = str(udf_diag.to_dict())
    assert "SECRET_HASH_SHOULD_NEVER_LEAK" not in serialized
    assert "/secret/path/to/udf.lma" not in serialized
    assert "JSerObject(" not in serialized
    assert "DE.siemens.ad." not in serialized

    # Renders cleanly in FBD, ST, IL
    udf_svg = render_fbd_svg(udf_diag, title=udf_diag.name)
    assert "B001" in udf_svg or "Gate1" in udf_svg
    st = lower_diagram_to_st(udf_diag)
    assert st and "JSerObject(" not in st
    il = render_diagram_il(udf_diag)
    assert "FUNCTION_BLOCK" in il and "JSerObject(" not in il

    # Click-to-jump markup on parent SVG and HTML dossier
    parent_svg = render_fbd_svg(parent, title=parent.name)
    assert 'data-jump-diagram="InterlockA"' in parent_svg
    assert "blk-jump" in parent_svg

    html = render_html_dossier(dossier)
    assert 'data-jump-diagram="InterlockA"' in html
    assert 'data-diagram-name="InterlockA"' in html
    assert 'data-diagram-name="Main"' in html
    assert "SECRET_HASH_SHOULD_NEVER_LEAK" not in html
