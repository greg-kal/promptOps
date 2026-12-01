import io
import hashlib
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import promptops


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class HarnessTests(unittest.TestCase):
    def test_preview_preserves_demo_contracts_for_both_models(self):
        folder = Path("docs/presentation/dec1")
        for model in ("qwen2.5-coder:14b", "llama3.1:8b"):
            for name in ("demo-prefix.txt", "demo-explanation.txt"):
                path = folder / name
                output = io.StringIO()
                with redirect_stdout(output):
                    args = promptops.parser().parse_args(["preview", "--model", model, "--prompt-file", str(path)])
                    args.run(args)
                result = output.getvalue().split("\nResult:\n", 1)[1].rstrip("\n")
                original = path.read_text().rstrip("\n")
                if name == "demo-prefix.txt":
                    self.assertEqual(result, original.replace("Write a function to find", "Find", 1))
                    self.assertIn("returned as an integer.", result)
                    self.assertIn("assert next_smallest_palindrome(99)==101", result)
                else:
                    self.assertEqual(result, original)
                    self.assertIn("Unchanged:", output.getvalue())

    def test_preview_stdin_and_experimental_suffix(self):
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO("Write a function to double an integer.")), redirect_stdout(output):
            args = promptops.parser().parse_args(["preview", "--model", "llama3.1:8b", "--prompt-file", "-", "--experimental-function-only"])
            args.run(args)
        self.assertIn("Experimental: scope_limit_v1", output.getvalue())
        self.assertIn("Return only the function, no explanation.", output.getvalue())

    def test_preview_discloses_system_conflict_without_replay_for_explanation_prompt(self):
        path = Path("docs/presentation/dec1/demo-explanation.txt")
        for model in ("qwen2.5-coder:14b", "llama3.1:8b"):
            for mode in ([], ["--experimental-selection"]):
                output = io.StringIO()
                with self.subTest(model=model, mode=mode), redirect_stdout(output):
                    args = promptops.parser().parse_args(["preview", "--model", model, "--prompt-file", str(path), *mode])
                    args.run(args)
                    preview = output.getvalue()
                    self.assertIn("Selected rule: original", preview)
                    self.assertIn("preserves the task's output request", preview)
                    self.assertIn(f'Generation system instruction: "{promptops.INSTRUCTIONS}"', preview)
                    self.assertIn("generation of an explanation is unverified", preview)
                    self.assertNotIn("Saved tokens:", preview)
                    self.assertNotIn("Saved verdicts:", preview)
                    self.assertEqual(preview.split("\nResult:\n", 1)[1], path.read_text() + "\n")

    def test_preview_keeps_a_prose_request_when_prefix_applies(self):
        output = io.StringIO()
        with redirect_stdout(output):
            args = promptops.parser().parse_args([
                "preview", "--model", "qwen2.5-coder:14b", "--experimental-selection",
                "--prompt", "Write a function to double an integer. Include a short paragraph about the approach.",
            ])
            args.run(args)
        self.assertIn("Selected rule: compress_prefix_v1", output.getvalue())
        self.assertEqual(output.getvalue().split("\nResult:\n", 1)[1],
                         "Double an integer. Include a short paragraph about the approach.\n")

    def test_load_dataset_uses_cached_jsonl_without_evalplus(self):
        with tempfile.TemporaryDirectory() as directory:
            row = {"task_id": "Mbpp/1", "prompt": "write code"}
            data = (json.dumps(row) + "\n").encode()
            Path(directory, "fixture.jsonl").write_bytes(data)
            with patch.dict(promptops.DATASETS, {"mbpp_plus": ("unused", "fixture.jsonl")}, clear=True):
                with patch.dict("os.environ", {"PROMPTOPS_CACHE_DIR": directory}):
                    tasks, digest = promptops.load_dataset("mbpp_plus")
            self.assertEqual(tasks["Mbpp/1"]["prompt"], "write code")
            self.assertEqual(digest, hashlib.md5(data).hexdigest())

    def test_load_coffe_prompts_uses_pinned_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            prompts = ["def example():\n    pass"]
            path = cache / "coffe" / f"prompts-{promptops.COFFE_REVISION}.json"
            path.parent.mkdir()
            data = json.dumps(prompts).encode()
            path.write_bytes(data)
            with patch.dict("os.environ", {"PROMPTOPS_CACHE_DIR": str(cache / "evalplus")}):
                loaded, digest = promptops.load_coffe_prompts()
            self.assertEqual(loaded, prompts)
            self.assertEqual(digest, hashlib.sha256(data).hexdigest())

    def test_command_coffe_smoke_records_load_only_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "coffe.json"
            args = type("Args", (), {"index": 0, "output": output})()
            with patch("promptops.load_coffe_prompts", return_value=(["prompt"], "dataset-hash")):
                promptops.command_coffe_smoke(args)
            manifest = json.loads(output.read_text())
            self.assertEqual(manifest["prompt_count"], 1)
            self.assertEqual(manifest["measurement"]["mode"], "load_only")
            self.assertFalse(manifest["measurement"]["instruction_measurement_attempted"])

    def test_stable_sample(self):
        task_ids = [f"Mbpp/{n}" for n in range(20)]
        self.assertEqual(promptops.stable_sample(task_ids, 5, 7), promptops.stable_sample(reversed(task_ids), 5, 7))
        self.assertNotEqual(promptops.stable_sample(task_ids, 5, 7), promptops.stable_sample(task_ids, 5, 8))

    def test_paired_correctness_interval_and_mcnemar(self):
        estimate, lower, upper = promptops.paired_profile_likelihood_ci(2, 1, 20)
        self.assertAlmostEqual(estimate, 0.05)
        self.assertAlmostEqual(lower, -0.1029, places=4)
        self.assertAlmostEqual(upper, 0.2110, places=4)
        self.assertEqual(promptops.exact_mcnemar_p(2, 1), 1.0)

    def test_seeded_shuffle_is_reproducible(self):
        rows = list(range(20))
        self.assertEqual(promptops.seeded_shuffle(rows, 42), promptops.seeded_shuffle(rows, 42))
        self.assertNotEqual(promptops.seeded_shuffle(rows, 42), promptops.seeded_shuffle(rows, 43))
        self.assertEqual(sorted(promptops.seeded_shuffle(rows, 42)), rows)

    def test_progress_prints_at_start_interval_and_finish(self):
        output = io.StringIO()
        with redirect_stdout(output):
            promptops.print_progress(0, 500, 0)
            promptops.print_progress(10, 500, 2)
            promptops.print_progress(250, 500, 2)
            promptops.print_progress(500, 500, 3)
        self.assertEqual(output.getvalue(),
                         "\r0% complete | 0/500 failed\r50% complete | 2/500 failed\r100% complete | 3/500 failed\n")

    def test_progress_reports_a_batch_crossing_an_interval(self):
        output = io.StringIO()
        with redirect_stdout(output):
            promptops.print_progress(260, 358, 2, previous=240)
            promptops.print_progress(280, 358, 3, previous=260)
        self.assertEqual(output.getvalue(), "\r73% complete | 2/358 failed")

    def test_extract_code_removes_markdown_fence(self):
        self.assertEqual(promptops.extract_code("```python\ndef f():\n    return 1\n```"), "def f():\n    return 1")

    def test_normalize_instruction_preserves_assertion(self):
        prompt = '\"\"\"\nWrite a python function to find a value.\nassert value(2) == 4\n\"\"\"\n'
        self.assertEqual(
            promptops.normalize_instruction(prompt),
            "Implement a function to find a value.\nExample: assert value(2) == 4",
        )

    def test_call_ollama_uses_reported_tokens(self):
        body = {
            "model": "qwen-test",
            "response": "def f(): return 1",
            "prompt_eval_count": 3,
            "eval_count": 4,
            "total_duration": 8_000_000,
            "done_reason": "stop",
        }

        def opener(request, timeout):
            self.assertEqual(request.full_url, promptops.OLLAMA_URL)
            self.assertEqual(timeout, 600)
            self.assertEqual(json.loads(request.data)["options"]["temperature"], 0)
            return FakeResponse(json.dumps(body).encode())

        result = promptops.call_ollama("write f", "qwen-test", 100, opener)
        self.assertEqual(result["generated_code"], "def f(): return 1")
        self.assertEqual(result["total_tokens"], 7)
        self.assertEqual(result["provider_duration_ms"], 8)

    def test_call_ollama_rejects_empty_fenced_code(self):
        body = {"response": "```python\n```"}
        with self.assertRaisesRegex(RuntimeError, "no code"):
            promptops.call_ollama("write f", "qwen-test", 100, lambda *_, **__: FakeResponse(json.dumps(body).encode()))

    def test_model_preflight_returns_immutable_digest(self):
        body = {
            "models": [
                {
                    "name": "qwen-test:14b",
                    "digest": "abc123",
                    "size": 42,
                    "details": {"quantization_level": "Q4_K_M"},
                }
            ]
        }

        def opener(request, timeout):
            self.assertEqual(request.full_url, promptops.OLLAMA_TAGS_URL)
            self.assertEqual(timeout, 10)
            return FakeResponse(json.dumps(body).encode())

        self.assertEqual(promptops.ollama_model_info("qwen-test:14b", opener)["digest"], "abc123")

    def test_model_preflight_accepts_implicit_latest_tag(self):
        def opener(_request, timeout):
            self.assertEqual(timeout, 10)
            return FakeResponse(b'{"models": [{"name": "qwen-test:latest", "digest": "abc123"}]}')

        self.assertEqual(promptops.ollama_model_info("qwen-test", opener)["digest"], "abc123")

    def test_model_preflight_rejects_missing_model(self):
        def opener(_request, timeout):
            self.assertEqual(timeout, 10)
            return FakeResponse(b'{"models": []}')

        with self.assertRaisesRegex(RuntimeError, "ollama pull missing:model"):
            promptops.ollama_model_info("missing:model", opener)

    def test_generate_rejects_changed_model_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "dataset": "mbpp_plus",
                "dataset_hash": "dataset-hash",
                "task_ids": ["Mbpp/1"],
            }))
            args = type("Args", (), {
                "manifest": manifest,
                "variants": None,
                "model": "qwen-test:14b",
                "expected_model_digest": "expected",
                "order_seed": 42,
                "max_output_tokens": 1024,
                "output": root / "run.jsonl",
            })()
            with patch("promptops.load_dataset", return_value=({"Mbpp/1": {"prompt": "prompt"}}, "dataset-hash")):
                with patch("promptops.ollama_model_info", return_value={"digest": "different"}):
                    with self.assertRaisesRegex(RuntimeError, "model digest changed"):
                        promptops.command_generate(args)

    def test_sample_refuses_to_overwrite_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "manifest.json"
            output.write_text("keep me")
            args = type("Args", (), {"dataset": "mbpp_plus", "count": 1, "seed": 0, "output": output})()
            with patch("promptops.load_dataset") as load_dataset:
                with self.assertRaises(FileExistsError):
                    promptops.command_sample(args)
                load_dataset.assert_not_called()

    def test_write_json_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "manifest.json"
            output.write_text("keep me")
            with self.assertRaises(FileExistsError):
                promptops.write_json(output, {"new": "value"})
            self.assertEqual(output.read_text(), "keep me")

    def test_sample_excludes_prior_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exclusion = root / "exclude.json"
            exclusion.write_text(json.dumps({
                "dataset": "mbpp_plus",
                "dataset_hash": "dataset-hash",
                "task_ids": ["Mbpp/1"],
            }))
            output = root / "manifest.json"
            args = type("Args", (), {
                "dataset": "mbpp_plus",
                "count": 1,
                "seed": 0,
                "exclude_manifest": exclusion,
                "output": output,
            })()
            tasks = {"Mbpp/1": {}, "Mbpp/2": {}}
            with patch("promptops.load_dataset", return_value=(tasks, "dataset-hash")):
                promptops.command_sample(args)
            self.assertEqual(json.loads(output.read_text())["task_ids"], ["Mbpp/2"])

    def test_variants_reject_empty_file(self):
        with tempfile.TemporaryDirectory() as directory:
            variants = Path(directory) / "variants.jsonl"
            variants.touch()
            with self.assertRaisesRegex(ValueError, "variants file is empty"):
                promptops.load_variants(variants, {"task_ids": ["Mbpp/1"]}, {})

    def test_export_filters_variant(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runs = root / "runs.jsonl"
            runs.write_text(
                json.dumps({"task_id": "Mbpp/1", "variant_id": "original", "generated_code": "pass"}) + "\n"
                + json.dumps({"task_id": "Mbpp/1", "variant_id": "rewrite", "generated_code": "raise Exception"}) + "\n"
            )
            output = root / "samples.jsonl"
            promptops.command_export(type("Args", (), {"runs": runs, "variant_id": "original", "output": output})())
            self.assertEqual(json.loads(output.read_text()), {"task_id": "Mbpp/1", "solution": "pass"})

    def test_variant_records_reject_duplicate_task_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            runs = Path(directory) / "runs.jsonl"
            runs.write_text(
                '{"task_id":"Mbpp/1","variant_id":"original","generated_code":"pass"}\n'
                '{"task_id":"Mbpp/1","variant_id":"original","generated_code":"pass"}\n'
            )
            with self.assertRaisesRegex(ValueError, "duplicate task ID"):
                promptops.variant_records(runs, "original")

    def test_write_dataset_subset_keeps_only_sample_tasks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataset = root / "dataset.jsonl"
            samples = root / "samples.jsonl"
            output = root / "subset.jsonl"
            dataset.write_text('{"task_id":"Mbpp/1"}\n{"task_id":"Mbpp/2"}\n')
            samples.write_text('{"task_id":"Mbpp/2","solution":"pass"}\n')
            promptops.write_dataset_subset(dataset, samples, output)
            self.assertEqual(promptops.read_jsonl(output), [{"task_id": "Mbpp/2"}])

    def test_canonical_records_merge_results(self):
        records = [{"task_id": "Mbpp/1", "generated_code": "pass"}]
        evaluation = {"eval": {"Mbpp/1": [{
            "base_status": "pass", "plus_status": "fail",
            "base_fail_tests": [], "plus_fail_tests": [[2]],
        }]}}
        row = promptops.canonical_records(records, evaluation)[0]
        self.assertEqual(row["base_status"], "pass")
        self.assertEqual(row["plus_status"], "fail")
        self.assertTrue(row["base_passed"])
        self.assertFalse(row["passed"])
        self.assertEqual(row["plus_fail_tests"], [[2]])
        self.assertIsNone(row["timed_out"])
        self.assertIsNone(row["execution_error_type"])

    def test_canonical_records_reject_unexpected_evalplus_results(self):
        records = [{"task_id": "Mbpp/1", "generated_code": "pass"}]
        with self.assertRaisesRegex(ValueError, "unexpected results"):
            promptops.canonical_records(records, {"eval": {"Mbpp/2": [{"plus_status": "pass"}]}})

    def test_canonical_records_preserve_execution_failure(self):
        records = [{"task_id": "Mbpp/1", "generated_code": "pass"}]
        row = promptops.canonical_records(records, execution_error="container failed")[0]
        self.assertEqual(row["execution_error_type"], "DockerEvaluationError")
        self.assertEqual(row["execution_error"], "container failed")
        self.assertIsNone(row["passed"])

    def test_canonical_records_preserve_generation_failure(self):
        records = [{"task_id": "Mbpp/1", "generated_code": None, "error": "model failed"}]
        row = promptops.canonical_records(records)[0]
        self.assertEqual(row["execution_error_type"], "GenerationUnavailable")
        self.assertEqual(row["execution_error"], "model failed")

    def test_evaluate_parser_accepts_singleton_batches(self):
        args = promptops.parser().parse_args([
            "evaluate", "--dataset", "mbpp_plus", "--runs", "runs.jsonl",
            "--work-dir", "work", "--output", "out.jsonl", "--batch-size", "1",
        ])
        self.assertEqual(args.batch_size, 1)

    def test_bisect_batch_preserves_order(self):
        first, second = promptops.bisect_batch(list(range(7)))
        self.assertEqual(first, [0, 1, 2])
        self.assertEqual(second, [3, 4, 5, 6])

    def test_evaluate_reports_docker_inspect_error(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            runs = folder / "runs.jsonl"
            promptops.write_jsonl(runs, [{"task_id": "Mbpp/1", "variant_id": "original",
                                          "dataset": "mbpp_plus", "generated_code": "pass"}])
            args = promptops.parser().parse_args([
                "evaluate", "--dataset", "mbpp_plus", "--runs", str(runs),
                "--work-dir", str(folder / "work"), "--output", str(folder / "out.jsonl"),
            ])
            with patch("promptops.docker_cli", return_value="docker"), \
                 patch("promptops.subprocess.run", return_value=Mock(returncode=1, stderr="permission denied")):
                with self.assertRaisesRegex(RuntimeError, "permission denied"):
                    promptops.command_evaluate(args)
            self.assertIn("permission denied", promptops.read_jsonl(args.output)[0]["execution_error"])

    def test_unbatched_worker_crash_recovers_both_halves(self):
        self.check_worker_crash_recovery(stalled=False)

    def test_worker_crash_in_logs_triggers_recovery_before_eof(self):
        self.check_worker_crash_recovery(stalled=True)

    def check_worker_crash_recovery(self, *, stalled):
        class StalledLogs(io.StringIO):
            def __next__(self):
                line = self.readline()
                if not line:
                    raise AssertionError("waited for more output after the worker crashed")
                return line

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            runs = folder / "runs.jsonl"
            promptops.write_jsonl(runs, [
                {"task_id": f"Mbpp/{i}", "variant_id": "original", "dataset": "mbpp_plus", "generated_code": "pass"}
                for i in (1, 2)
            ])
            calls = []
            stopped = []

            def fake_run(command, **_):
                if command[1] == "kill":
                    self.assertTrue(stalled)
                    self.assertEqual(len(calls), 1)
                    self.assertEqual(command[2], calls[0][calls[0].index("--name") + 1])
                    stopped.append(command[2])
                return Mock(returncode=0)

            def fake_popen(command, **_):
                calls.append(command)
                if len(calls) > 1:
                    batch_dir = Path(next(arg[:-5] for arg in command if arg.endswith(":/app")))
                    samples = promptops.read_jsonl(batch_dir / "samples.jsonl")
                    result = {"eval": {row["task_id"]: [{"base_status": "pass", "plus_status": "pass"}]
                                       for row in samples}}
                    (batch_dir / "samples_eval_results.json").write_text(json.dumps(result))
                elif stalled:
                    def wait(timeout):
                        self.assertTrue(stopped, "Docker was not stopped before waiting")
                        self.assertEqual(timeout, 10)
                        return 137

                    return Mock(stdout=StalledLogs("concurrent.futures.process.BrokenProcessPool: worker died\n"),
                                wait=wait)
                return Mock(stdout=io.StringIO(""), wait=Mock(return_value=137 if len(calls) == 1 else 0))

            args = promptops.parser().parse_args([
                "evaluate", "--dataset", "mbpp_plus", "--runs", str(runs),
                "--work-dir", str(folder / "work"), "--output", str(folder / "out.jsonl"),
            ])
            with patch("promptops.docker_cli", return_value="docker"), \
                 patch("promptops.subprocess.run", side_effect=fake_run), \
                 patch("promptops.subprocess.Popen", side_effect=fake_popen), \
                 patch("promptops.load_dataset"), patch("promptops.write_dataset_subset"):
                with redirect_stdout(io.StringIO()):
                    promptops.command_evaluate(args)
            self.assertEqual(len(calls), 3)
            self.assertEqual(len(stopped), int(stalled))
            self.assertEqual([(row["task_id"], row["passed"]) for row in promptops.read_jsonl(args.output)],
                             [("Mbpp/1", True), ("Mbpp/2", True)])

    def test_docker_evaluation_disables_network(self):
        command = promptops.docker_eval_command(
            "mbpp_plus", Path("runs/eval"), "evalplus:test", memory="4g", pids_limit=512
        )
        self.assertIn("--network=none", command)
        self.assertIn("--read-only", command)
        self.assertIn(f"{(Path('runs/eval') / 'evalplus-cache').resolve()}:/root/.cache/evalplus", command)
        self.assertIn("--cap-drop=ALL", command)
        self.assertIn("--pull=never", command)
        self.assertIn("--memory=4g", command)
        self.assertIn("--pids-limit=512", command)
        self.assertEqual(command[-8:], [
            "python", "-m", "evalplus.evaluate", "mbpp", "--samples", "/app/samples.jsonl",
            "--parallel", "1",
        ])

    def test_docker_cli_falls_back_to_docker_desktop(self):
        with patch("promptops.shutil.which", return_value=None):
            with patch("promptops.Path.is_file", return_value=True):
                self.assertTrue(promptops.docker_cli().endswith("/.docker/bin/docker"))


if __name__ == "__main__":
    unittest.main()
