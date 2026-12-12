# Tests sur PC du code portable du gabarit ToF (construction du signal)
# Linux, WSL2 ou Windows (MSYS2) : sous Windows, Python s'appelle python et le programme test_host.exe
ifeq ($(OS),Windows_NT)
PYTHON ?= python
# Python en UTF-8 : sinon print() échoue sur « → », « ↔ »… (cp1252)
export PYTHONUTF8 := 1
ifeq ($(origin CC),default)
CC     := gcc
endif
EXE    := .exe
else
PYTHON ?= python3
EXE    :=
endif
FW     := ../NUCLEO_L476RG_TOF_TEMPLATE
CFLAGS := -std=c99 -Wall -Wextra -Werror -O2 -I$(FW)/Inc
SRCS   := test_host.c $(FW)/Src/signal.c

test_host$(EXE): $(SRCS) $(wildcard $(FW)/Inc/*.h)
	$(CC) $(CFLAGS) -o $@ $(SRCS) -lm

test: test_host$(EXE) profil collecte cubeide exemples
	./test_host$(EXE)

# Parcours Gestes, PFC et Sentinelle (exemples/) : leurs fichiers compilent, et leur signal.c produit des
# signaux sur un flux de trames simulées (flux_*.h).
EX     := ../exemples/gestes
PFCX   := ../exemples/pierre_feuille_ciseaux
SENX   := ../exemples/sentinelle
exemples:
	@rm -rf build_ex && mkdir build_ex
	@cp $(FW)/Inc/tof_frame.h $(EX)/app_config.h $(EX)/signal.h $(EX)/signal.c $(EX)/signal_v1.c build_ex/
	@$(CC) $(CFLAGS:-I$(FW)/Inc=) -Ibuild_ex -I. -o build_ex/ex$(EXE) ex_gestes.c build_ex/signal.c -lm
	@$(CC) $(CFLAGS:-I$(FW)/Inc=) -Ibuild_ex -c -o build_ex/v1.o build_ex/signal_v1.c
	@./build_ex/ex$(EXE) > build_ex/ex.txt
	@n=$$(grep -c '^geste' build_ex/ex.txt); [ $$n -gt 0 ] \
	  && echo "  ok    : parcours Gestes : $$n gestes decoupes sur le flux simule ; signal_v1.c compile" \
	  || { echo "ECHEC : exemples/gestes/signal.c ne produit aucun geste"; exit 1; }
	@rm -rf build_pfc && mkdir build_pfc
	@cp $(FW)/Inc/tof_frame.h $(FW)/Inc/signal.h $(PFCX)/app_config.h $(PFCX)/signal.c $(PFCX)/signal_v1.c build_pfc/
	@set -e; for m in 0 1; do \
	  $(CC) $(CFLAGS:-I$(FW)/Inc=) -DAPP_MODE=$$m -Ibuild_pfc -I. -o build_pfc/ex$$m$(EXE) ex_pfc.c build_pfc/signal.c -lm; \
	  ./build_pfc/ex$$m$(EXE) > build_pfc/ex$$m.txt; \
	  [ $$(wc -l < build_pfc/ex$$m.txt) -gt 0 ] || { echo "ECHEC : exemples/pierre_feuille_ciseaux/signal.c (APP_MODE=$$m) ne produit aucun signal"; exit 1; }; \
	done
	@$(CC) $(CFLAGS:-I$(FW)/Inc=) -Ibuild_pfc -c -o build_pfc/v1.o build_pfc/signal_v1.c
	@$(CC) $(CFLAGS:-I$(FW)/Inc=) -I$(PFCX) -c -o build_pfc/rps.o $(PFCX)/rps_game.c
	@echo "  ok    : parcours PFC : $$(wc -l < build_pfc/ex0.txt) signaux en collecte, $$(wc -l < build_pfc/ex1.txt) en jeu ; signal_v1.c et rps_game.c compilent"
	@rm -rf build_sen && mkdir build_sen
	@cp $(FW)/Inc/tof_frame.h $(FW)/Inc/signal.h $(SENX)/app_config.h $(SENX)/signal.c $(SENX)/scene.c $(SENX)/scene.h build_sen/
	@$(CC) $(CFLAGS:-I$(FW)/Inc=) -Ibuild_sen -I. -o build_sen/ex$(EXE) ex_sentinelle.c build_sen/signal.c build_sen/scene.c -lm
	@./build_sen/ex$(EXE) > build_sen/ex.txt
	@n=$$(grep -c '^signal' build_sen/ex.txt); [ $$n -gt 0 ] && grep -q 'alarme 1' build_sen/ex.txt \
	  && echo "  ok    : parcours Sentinelle : $$n signaux, $$(grep -c 'alarme [12]' build_sen/ex.txt) alarmes levees ou retirees sur la scene simulee" \
	  || { echo "ECHEC : exemples/sentinelle/ (signal.c, scene.c) : aucun signal ou aucune alarme"; exit 1; }

# Profil de collecte et lanceurs template_logger*.py, cohérents avec le firmware (Inc/app_config.h)
profil:
	$(PYTHON) test_profil.py

# Outil de collecte commun (outils/)
collecte:
	$(MAKE) -C ../../outils/tests test

clean:
	rm -rf test_host test_host.exe build_ex build_pfc build_sen

.PHONY: test profil collecte cubeide exemples clean

# .cproject du projet CubeIDE : chaîne d'outils, cible MCU, script de liaison. CubeIDE les abîme parfois
# à l'import (« make not found », « Not able to get mcu target ») : voir ../../CUBEIDE_IMPORT.md
cubeide:
	@$(PYTHON) ../../cubeide_cible.py --check ../NUCLEO_*
