#!/bin/bash
tmux kill-session -t aegis 2>/dev/null
tmux new-session -d -s aegis -n 'trading'
tmux split-window -v -t aegis:trading
tmux send-keys -t aegis:trading.0 "cd ~/trading-bot && WINEPREFIX=~/.wine WINEARCH=win64 wine python -m mt5linux" C-m
tmux send-keys -t aegis:trading.1 "sleep 4 && cd ~/trading-bot && source venv/bin/activate && python3 main.py" C-m
tmux attach -t aegis
