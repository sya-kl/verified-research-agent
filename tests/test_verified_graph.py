import os
import unittest
from unittest.mock import patch

import httpx

from ollama_deep_researcher import verified_graph as agent


PASSAGE = {"url": "https://docs.python.org/3.13/whatsnew/3.13.html#to3",
           "text": "Python 3.13 removes the lib2to3 module.", "reference": True}


class VerifiedGraphTests(unittest.TestCase):
    def run_graph(self, research_rounds, search_budget=2):
        with (
            patch.dict(os.environ, {"MAX_WEB_RESEARCH_LOOPS": str(search_budget)}),
            patch.object(agent, "generate_query", return_value={"search_query": "Python 3.13 lib2to3"}),
            patch.object(agent, "documentation_passages", return_value=[PASSAGE]) as docs,
            patch.object(agent, "search_web", return_value={"results": []}) as search,
            patch.object(agent, "ask_json", side_effect=research_rounds),
        ):
            result = agent.graph.invoke({
                "research_topic": "Python 3.13 lib2to3",
                "reference_urls": [PASSAGE["url"]],
            })
        self.assertEqual(result["search_count"], search.call_count)
        docs.assert_called_once_with(PASSAGE["url"])
        return result, [call.args[0] for call in search.call_args_list]

    def test_supported_report_uses_original_quote_and_url(self):
        result, queries = self.run_graph([
            {"claims": [{"claim": "lib2to3 was removed", "passage_id": "P1",
                         "quote": "A quote the model invented"}]},
            {"supported": ["C1"]},
        ])
        self.assertEqual(len(queries), 1)
        self.assertEqual(result["claims"][0]["quote"], PASSAGE["text"])
        self.assertEqual(result["claims"][0]["url"], PASSAGE["url"])
        self.assertNotIn("invented", result["running_summary"])

    def test_missing_evidence_triggers_single_targeted_follow_up(self):
        report, queries = self.run_graph([
            {"claims": [{"claim": "lib2to3 was removed", "passage_id": "P99"}]},
            {"query": "site:docs.python.org Python 3.13 lib2to3 removed"},
            {"claims": [{"claim": "lib2to3 was removed", "passage_id": "P1"}]},
            {"supported": ["C1"]},
        ])
        self.assertEqual(len(queries), 2)
        self.assertTrue(queries[-1].startswith("site:docs.python.org"))
        self.assertEqual(report["claims"][0]["status"], "supported")

    def test_judge_rejection_never_publishes_a_citation(self):
        report, queries = self.run_graph([
            {"claims": [{"claim": "lib2to3 was introduced", "passage_id": "P1"}]},
            {"supported": []},
        ], search_budget=1)
        self.assertEqual(len(queries), 1)
        self.assertEqual(report["claims"][0]["status"], "unverified")
        self.assertIn("### 待核实", report["running_summary"])
        self.assertNotIn(PASSAGE["url"], report["running_summary"])

    def test_two_search_limit_even_when_evidence_is_still_missing(self):
        report, queries = self.run_graph([
            {}, {"query": ""}, {"claims": "invalid"},
        ], search_budget=9)
        self.assertEqual(queries, ["Python 3.13 lib2to3"] * 2)
        self.assertEqual(report["claims"], [])
        self.assertIn("待核实", report["running_summary"])

    def test_search_snippets_do_not_support_claims_when_fetching_is_disabled(self):
        with (
            patch.dict(os.environ, {"FETCH_FULL_PAGE": "false", "MAX_WEB_RESEARCH_LOOPS": "1"}),
            patch.object(agent, "generate_query", return_value={"search_query": "lib2to3"}),
            patch.object(agent, "search_web", return_value={"results": [
                {"url": PASSAGE["url"], "content": PASSAGE["text"], "raw_content": PASSAGE["text"]},
            ]}),
            patch.object(agent, "ask_json") as model,
        ):
            result = agent.graph.invoke({"research_topic": "lib2to3"})
        model.assert_not_called()
        self.assertEqual(result["claims"], [])
        self.assertTrue(result["gaps"])

    def test_retry_preserves_verified_claims_and_targets_uncovered_terms(self):
        prior = {"claim": "cgi was removed", "status": "supported",
                 "url": PASSAGE["url"], "quote": "Python 3.13 removes cgi."}
        state = agent.ResearchState(
            research_topic="Python 3.13 removals", search_query="lib2to3",
            focus_terms=["cgi", "lib2to3"], passages=[PASSAGE], claims=[prior],
            search_count=2,
        )
        with patch.object(agent, "ask_json", side_effect=[
            {"claims": [{"claim": "lib2to3 was removed", "passage_id": "P1"}]},
            {"supported": ["C1"]},
        ]) as model:
            result = agent.verify(state, {})
        self.assertEqual(model.call_args_list[0].args[2]["focus_terms"], ["lib2to3"])
        self.assertEqual(result["claims"][0], prior)
        self.assertEqual(result["claims"][1]["status"], "supported")
        self.assertEqual(result["gaps"], [])

    def test_model_vote_cannot_attach_an_unrelated_focus_term_to_a_quote(self):
        records = agent.citation_records(
            [{"claim": "cgi and lib2to3 were removed", "passage_id": "P1"}],
            {"P1": PASSAGE}, {"C1"}, {"cgi", "lib2to3"},
        )
        self.assertEqual(records[0]["status"], "unverified")
        self.assertNotIn("quote", records[0])

    def test_official_reference_preserves_section_anchor(self):
        html = '<html><body><section id="to3"><p>Python 3.13 removes <code>lib2to3</code>.</p></section></body></html>'
        response = httpx.Response(200, text=html, request=httpx.Request("GET", PASSAGE["url"]))
        with patch.object(agent.httpx, "get", return_value=response) as fetch:
            passages = agent.documentation_passages(PASSAGE["url"])
        self.assertEqual(fetch.call_args.args[0], PASSAGE["url"].split("#")[0])
        self.assertEqual(passages[0]["url"], PASSAGE["url"])
        self.assertIn("lib2to3", passages[0]["text"])
        with self.assertRaises(ValueError):
            agent.documentation_passages("https://docs.python.org.evil.example/")


if __name__ == "__main__":
    unittest.main()
