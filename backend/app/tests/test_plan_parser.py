from app.monitoring.plan_analyzer import analyze_execution_plan


def test_execution_plan_parser_and_recommendations() -> None:
    sample_plan = {
        "Plan": {
            "Node Type": "Sort",
            "Startup Cost": 1245.5,
            "Total Cost": 1320.8,
            "Plan Rows": 15000,
            "Plan Width": 64,
            "Sort Key": ["created_at DESC"],
            "Sort Space Type": "Disk",
            "Plans": [
                {
                    "Node Type": "Seq Scan",
                    "Relation Name": "orders",
                    "Alias": "orders",
                    "Startup Cost": 0.0,
                    "Total Cost": 980.0,
                    "Plan Rows": 15000,
                    "Plan Width": 64,
                    "Filter": "(customer_id = 105)",
                    "Actual Rows": 250000,
                    "Actual Total Time": 42.3,
                    "Actual Loops": 1,
                }
            ],
        }
    }

    root, findings, recs = analyze_execution_plan(sample_plan)
    assert root.node_type == "Sort"
    assert root.is_expensive is True
    assert len(root.children) == 1

    seq_node = root.children[0]
    assert seq_node.node_type == "Seq Scan"
    assert seq_node.relation_name == "orders"
    assert seq_node.is_expensive is True

    finding_titles = [f.title for f in findings]
    assert any("Sequential Scan on 'orders'" in t for t in finding_titles)
    assert any("Explicit Sort Operation" in t for t in finding_titles)
    assert any("Row Estimate Mismatch" in t for t in finding_titles)

    assert len(recs) == 1
    assert "orders" in recs[0].title
    assert "CREATE INDEX" in (recs[0].suggested_sql or "")
