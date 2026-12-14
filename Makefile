.PHONY: install test lint evals evals-live run package-lambda guardrail-plan clean

install:            ## Install dev dependencies
	pip install -r requirements-dev.txt

lint:               ## Lint and format check
	ruff check . && ruff format --check .

test:               ## Unit + offline end-to-end tests (no AWS needed)
	pytest -q --cov=app/agent --cov-report=term-missing

evals:              ## Offline golden-set evaluation (scripted model)
	python evals/run_evals.py

evals-live:         ## Live evaluation against Bedrock (needs AWS credentials)
	python evals/run_evals.py --live --min-pass-rate 0.8

run:                ## Serve the agent locally on :8080 (calls Bedrock)
	python app/agent/main.py

package-lambda:     ## Build the Gateway Lambda target zip in build/
	rm -rf build/lambda && mkdir -p build/lambda
	cp gateway/lambda_tools/handler.py app/agent/tools/store.py build/lambda/
	cp app/agent/data/orders.json build/lambda/orders.json
	cd build/lambda && zip -qr ../refund-tools-lambda.zip .
	@echo "Set ORDERS_DATA_FILE=/var/task/orders.json on the function"

guardrail-plan:     ## Print the guardrail request without calling AWS
	python guardrails/create_guardrail.py --dry-run

clean:
	rm -rf build .pytest_cache .ruff_cache evals/report.json
