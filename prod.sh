#!/bin/bash
source venv/bin/activate
hypercorn main:app --bind 5000 --workers 2