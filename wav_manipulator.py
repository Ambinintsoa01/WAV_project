#!/usr/bin/env python3
"""
TP : Manipulation Binaire du Format WAV
Outil interactif - toutes les étapes du TP
Contrainte : pas de bibliothèque audio/WAV, manipulation manuelle des octets
"""

import struct
import math
import os
import sys
import array


# ─────────────────────────────────────────────────────────────────────────────
#  UTILITAIRES RIFF / WAV
# ─────────────────────────────────────────────────────────────────────────────

def read_le_int(data: bytes, offset: int, size: int, signed: bool = False) -> int:
    """Lit un entier Little-Endian depuis un tableau d'octets."""
    return int.from_bytes(data[offset:offset + size], byteorder='little', signed=signed)

def write_le_int(value: int, size: int, signed: bool = False) -> bytes:
    """Écrit un entier en Little-Endian."""
    return value.to_bytes(size, byteorder='little', signed=signed)


class WAVFile:
    """Représentation d'un fichier WAV parsé manuellement."""

    def __init__(self):
        self.raw: bytes = b""
        # Champs d'en-tête
        self.audio_format: int = 1          # 1 = PCM
        self.num_channels: int = 1
        self.sample_rate: int = 44100
        self.bits_per_sample: int = 16
        self.byte_rate: int = 0
        self.block_align: int = 0
        # Données
        self.data_offset: int = 0           # offset dans raw
        self.data_size: int = 0
        self.samples: list[int] = []        # échantillons (entiers signés)

    # ── ÉTAPE 1 ─ Parsing ────────────────────────────────────────────────────

    def load(self, filepath: str) -> None:
        """Charge et parse un fichier WAV en mode binaire."""
        with open(filepath, 'rb') as f:
            self.raw = f.read()

        # Vérification RIFF + WAVE
        if self.raw[0:4] != b'RIFF':
            raise ValueError("Pas un fichier RIFF valide.")
        if self.raw[8:12] != b'WAVE':
            raise ValueError("Pas un fichier WAVE valide.")

        # Parcours des chunks
        pos = 12
        while pos < len(self.raw) - 8:
            chunk_id = self.raw[pos:pos + 4]
            chunk_size = read_le_int(self.raw, pos + 4, 4)

            if chunk_id == b'fmt ':
                self.audio_format   = read_le_int(self.raw, pos + 8,  2)
                self.num_channels   = read_le_int(self.raw, pos + 10, 2)
                self.sample_rate    = read_le_int(self.raw, pos + 12, 4)
                self.byte_rate      = read_le_int(self.raw, pos + 16, 4)
                self.block_align    = read_le_int(self.raw, pos + 20, 2)
                self.bits_per_sample = read_le_int(self.raw, pos + 22, 2)

            elif chunk_id == b'data':
                self.data_offset = pos + 8
                self.data_size   = chunk_size
                self._decode_samples()

            pos += 8 + chunk_size
            if chunk_size % 2 != 0:   # padding octet
                pos += 1

    def _decode_samples(self) -> None:
        """Décode les octets bruts en liste d'entiers signés."""
        raw_data = self.raw[self.data_offset: self.data_offset + self.data_size]
        bps = self.bits_per_sample
        self.samples = []

        if bps == 8:
            # 8 bits : non signé (0-255) → on centre à 0
            self.samples = [b - 128 for b in raw_data]
        elif bps == 16:
            fmt = f"<{len(raw_data)//2}h"
            self.samples = list(struct.unpack(fmt, raw_data))
        elif bps == 32:
            fmt = f"<{len(raw_data)//4}i"
            self.samples = list(struct.unpack(fmt, raw_data))
        else:
            raise ValueError(f"Profondeur {bps} bits non supportée.")

    def print_header(self) -> None:
        """Affiche les infos d'en-tête."""
        stereo_str = {1: "Mono", 2: "Stéréo"}.get(self.num_channels,
                                                    f"{self.num_channels} canaux")
        print(f"""
  ┌─ En-tête WAV ──────────────────────────────┐
  │  Format audio     : {'PCM' if self.audio_format == 1 else self.audio_format}
  │  Canaux           : {self.num_channels} ({stereo_str})
  │  Fréq. éch.       : {self.sample_rate} Hz
  │  Bits/échantillon : {self.bits_per_sample} bits
  │  Byte rate        : {self.byte_rate} octets/s
  │  Block align      : {self.block_align} octets
  │  Nb échantillons  : {len(self.samples)}
  │  Durée estimée    : {len(self.samples) / self.num_channels / self.sample_rate:.2f} s
  │  Offset data      : {self.data_offset}
  └────────────────────────────────────────────┘""")

    # ── CONSTRUCTION / EXPORT ────────────────────────────────────────────────

    def _encode_samples(self, samples: list[int], bps: int) -> bytes:
        """Encode une liste d'entiers en octets bruts."""
        if bps == 8:
            return bytes([max(0, min(255, s + 128)) for s in samples])
        elif bps == 16:
            out = bytearray(len(samples) * 2)
            for i, s in enumerate(samples):
                s = max(-32768, min(32767, s))
                struct.pack_into('<h', out, i * 2, s)
            return bytes(out)
        elif bps == 32:
            out = bytearray(len(samples) * 4)
            for i, s in enumerate(samples):
                struct.pack_into('<i', out, i * 4, s)
            return bytes(out)
        else:
            raise ValueError(f"Profondeur {bps} bits non supportée.")

    def build_wav(self, samples: list[int], sample_rate: int,
                  num_channels: int, bits_per_sample: int) -> bytes:
        """Construit un fichier WAV valide depuis zéro."""
        audio_data = self._encode_samples(samples, bits_per_sample)
        block_align = num_channels * (bits_per_sample // 8)
        byte_rate   = sample_rate * block_align
        data_size   = len(audio_data)
        chunk_size  = 36 + data_size   # taille totale - 8

        header  = b'RIFF'
        header += write_le_int(chunk_size, 4)
        header += b'WAVE'
        # fmt chunk
        header += b'fmt '
        header += write_le_int(16, 4)                  # taille fmt PCM
        header += write_le_int(1, 2)                   # PCM
        header += write_le_int(num_channels, 2)
        header += write_le_int(sample_rate, 4)
        header += write_le_int(byte_rate, 4)
        header += write_le_int(block_align, 2)
        header += write_le_int(bits_per_sample, 2)
        # data chunk
        header += b'data'
        header += write_le_int(data_size, 4)

        return header + audio_data

    def save(self, filepath: str, samples: list[int], sample_rate: int,
             num_channels: int, bits_per_sample: int) -> None:
        wav_bytes = self.build_wav(samples, sample_rate, num_channels, bits_per_sample)
        with open(filepath, 'wb') as f:
            f.write(wav_bytes)
        size_kb = len(wav_bytes) / 1024
        print(f"  ✅ Fichier sauvegardé : {filepath}  ({size_kb:.1f} Ko)")


# ─────────────────────────────────────────────────────────────────────────────
#  ÉTAPE 2 – Réduction de qualité
# ─────────────────────────────────────────────────────────────────────────────

def sous_echantillonnage(wav: WAVFile, methode: str = 'moyenne') -> tuple:
    """
    Divise la fréquence d'échantillonnage par 2.
    methode: 'moyenne' ou 'max'
    Retourne (new_samples, new_sample_rate)
    """
    s = wav.samples
    new_samples = []
    for i in range(0, len(s) - 1, 2):
        if methode == 'max':
            val = s[i] if abs(s[i]) >= abs(s[i + 1]) else s[i + 1]
        else:
            val = (s[i] + s[i + 1]) // 2
        new_samples.append(val)

    new_sr = wav.sample_rate // 2
    print(f"  Méthode        : {methode}")
    print(f"  Fréquence orig : {wav.sample_rate} Hz  →  {new_sr} Hz")
    print(f"  Échantillons   : {len(s)}  →  {len(new_samples)}")
    return new_samples, new_sr


def reduction_quantification(wav: WAVFile, new_bits: int = 8) -> list:
    """
    Réduit la résolution de quantification.
    Ex : 16 bits → 8 bits via décalage à droite.
    """
    old_bits = wav.bits_per_sample
    shift = old_bits - new_bits          # ex: 16-8 = 8
    max_val = (1 << (new_bits - 1)) - 1  # ex: 127 pour 8 bits
    min_val = -(1 << (new_bits - 1))     # ex: -128

    new_samples = []
    for s in wav.samples:
        reduced = s >> shift             # division par 2^shift
        reduced = max(min_val, min(max_val, reduced))
        new_samples.append(reduced)

    print(f"  {old_bits} bits → {new_bits} bits  (décalage droite de {shift})")
    print(f"  Plage valeurs  : [{min_val}, {max_val}]")
    return new_samples


# ─────────────────────────────────────────────────────────────────────────────
#  ÉTAPE 3 – Traitement du signal
# ─────────────────────────────────────────────────────────────────────────────

def desaturation(wav: WAVFile, seuil_ratio: float = 0.95) -> list:
    """
    Détecte les échantillons saturés et applique un soft-clipping.
    seuil_ratio : fraction de la valeur max considérée comme seuil de saturation.
    """
    max_val = (1 << (wav.bits_per_sample - 1)) - 1
    seuil   = int(max_val * seuil_ratio)

    nb_satures = sum(1 for s in wav.samples if abs(s) > seuil)

    def soft_clip(x: int) -> int:
        """Soft-clipping via tangente hyperbolique."""
        if abs(x) <= seuil:
            return x
        # Normalise entre -1 et 1, applique tanh, re-scale
        norm = x / max_val
        clipped = math.tanh(norm * 1.5) / math.tanh(1.5)
        return int(clipped * max_val)

    new_samples = [soft_clip(s) for s in wav.samples]
    print(f"  Seuil saturation : ±{seuil}  (sur max ±{max_val})")
    print(f"  Échantillons saturés détectés : {nb_satures}")
    print(f"  Soft-clipping appliqué (tanh)")
    return new_samples


def normalisation(wav: WAVFile, target_ratio: float = 0.95) -> list:
    """
    Normalise le signal pour que l'amplitude max atteigne target_ratio * max_val.
    """
    max_val     = (1 << (wav.bits_per_sample - 1)) - 1
    amp_max     = max(abs(s) for s in wav.samples)

    if amp_max == 0:
        print("  Signal silencieux, rien à normaliser.")
        return wav.samples[:]

    gain = (max_val * target_ratio) / amp_max
    new_samples = [max(-max_val - 1, min(max_val, int(s * gain)))
                   for s in wav.samples]

    print(f"  Amplitude max originale : {amp_max}")
    print(f"  Gain appliqué           : {gain:.4f}")
    print(f"  Amplitude max résultante: {max(abs(s) for s in new_samples)}")
    return new_samples


# ─────────────────────────────────────────────────────────────────────────────
#  ÉTAPE 4 – Spatialisation
# ─────────────────────────────────────────────────────────────────────────────

def extraire_canal_gauche(wav: WAVFile) -> list:
    """
    Extrait le canal gauche d'un fichier stéréo entrelacé.
    Format stéréo : [L, R, L, R, ...]
    """
    if wav.num_channels != 2:
        raise ValueError("Le fichier doit être stéréo (2 canaux).")
    gauche = wav.samples[0::2]
    print(f"  Canal gauche extrait : {len(gauche)} échantillons")
    return gauche


def stereo_vers_21(wav: WAVFile) -> tuple:
    """
    Stéréo 2.0 → 2.1 : ajoute un canal LFE (moyenne L+R).
    Format de sortie entrelacé : [L, R, Sub, L, R, Sub, ...]
    """
    if wav.num_channels != 2:
        raise ValueError("Le fichier doit être stéréo.")
    L = wav.samples[0::2]
    R = wav.samples[1::2]
    n = min(len(L), len(R))
    new_samples = []
    for i in range(n):
        sub = (L[i] + R[i]) // 2
        new_samples.extend([L[i], R[i], sub])
    print(f"  2.0 → 2.1 : {n} frames, 3 canaux [L, R, Sub]")
    print(f"  Canal LFE = moyenne(L, R)")
    return new_samples, 3


def stereo_vers_51(wav: WAVFile, attenuation_arriere: float = 0.5) -> tuple:
    """
    Up-mix stéréo → 5.1 [L, R, C, LFE, Ls, Rs].
    C   = (L + R) / 2
    LFE = (L + R) / 2  (identique à C, simplifié)
    Ls  = L * attenuation
    Rs  = R * attenuation
    """
    if wav.num_channels != 2:
        raise ValueError("Le fichier doit être stéréo.")
    max_val = (1 << (wav.bits_per_sample - 1)) - 1
    L = wav.samples[0::2]
    R = wav.samples[1::2]
    n = min(len(L), len(R))
    new_samples = []
    for i in range(n):
        C   = (L[i] + R[i]) // 2
        LFE = C
        Ls  = int(L[i] * attenuation_arriere)
        Rs  = int(R[i] * attenuation_arriere)
        Ls  = max(-max_val - 1, min(max_val, Ls))
        Rs  = max(-max_val - 1, min(max_val, Rs))
        new_samples.extend([L[i], R[i], C, LFE, Ls, Rs])
    print(f"  2.0 → 5.1 : {n} frames, 6 canaux [L, R, C, LFE, Ls, Rs]")
    print(f"  Atténuation arrière : {attenuation_arriere}")
    return new_samples, 6


# ─────────────────────────────────────────────────────────────────────────────
#  ÉTAPE 6 – Synthèse d'onde sinusoïdale (440 Hz)
# ─────────────────────────────────────────────────────────────────────────────

def generer_sinus_440(sample_rate: int = 44100, duration: float = 1.0,
                      amplitude_ratio: float = 0.8,
                      bits_per_sample: int = 16) -> list:
    """
    Génère une onde sinusoïdale pure à 440 Hz (note La).
    """
    max_val   = (1 << (bits_per_sample - 1)) - 1
    amplitude = int(max_val * amplitude_ratio)
    freq      = 440.0
    n_samples = int(sample_rate * duration)

    samples = []
    for i in range(n_samples):
        t = i / sample_rate
        val = int(amplitude * math.sin(2 * math.pi * freq * t))
        samples.append(val)

    print(f"  Onde sinusoïdale 440 Hz générée")
    print(f"  Fréq. éch. : {sample_rate} Hz | Durée : {duration} s")
    print(f"  Amplitude  : {amplitude} / {max_val}  ({amplitude_ratio*100:.0f}%)")
    print(f"  Nb échantillons : {len(samples)}")
    return samples


def generer_sinus_440_51(sample_rate: int = 44100, duration: float = 3.0,
                         bits_per_sample: int = 16) -> tuple:
    """
    Génère un sinus 440 Hz qui 'voyage' entre les 6 canaux 5.1 au fil du temps.
    L'amplitude de chaque canal suit une sinusoïde de déplacement lent.
    """
    max_val   = (1 << (bits_per_sample - 1)) - 1
    amplitude = int(max_val * 0.8)
    freq      = 440.0
    n_frames  = int(sample_rate * duration)
    n_channels = 6
    travel_freq = 1.0 / duration  # un tour complet sur la durée

    samples = []
    for i in range(n_frames):
        t        = i / sample_rate
        base_val = amplitude * math.sin(2 * math.pi * freq * t)
        # Position angulaire du son dans l'espace surround
        angle    = 2 * math.pi * travel_freq * t
        # Gains par canal (cosinus/sinus décalés)
        gains    = [
            max(0.0, math.cos(angle)),            # L
            max(0.0, math.cos(angle - math.pi)),  # R
            max(0.0, math.cos(angle - math.pi / 2)),  # C
            0.3,                                  # LFE constant
            max(0.0, math.cos(angle - 3 * math.pi / 2)),  # Ls
            max(0.0, math.cos(angle - math.pi * 2)),       # Rs
        ]
        for g in gains:
            val = int(base_val * g)
            val = max(-max_val - 1, min(max_val, val))
            samples.append(val)

    print(f"  Sinus 440 Hz 5.1 généré : {n_frames} frames × 6 canaux")
    print(f"  Le son 'tourne' à {travel_freq:.2f} Hz dans l'espace surround")
    return samples, n_channels


# ─────────────────────────────────────────────────────────────────────────────
#  INTERFACE INTERACTIVE
# ─────────────────────────────────────────────────────────────────────────────

def banner():
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║         TP : Manipulation Binaire du Format WAV                      ║
║         Manipulation 100% manuelle des octets (Little-Endian)        ║
╚══════════════════════════════════════════════════════════════════════╝
""")

def menu():
    print("""
  ┌─ MENU PRINCIPAL ─────────────────────────────────────────────────┐
  │  1  → Charger un fichier WAV                                      │
  │  ── Étape 1 : Analyse ───────────────────────────────────────────│
  │  2  → Afficher l'en-tête (parsing)                                │
  │  3  → Afficher les 20 premiers octets bruts (hex)                 │
  │  ── Étape 2 : Réduction qualité ────────────────────────────────  │
  │  4  → Sous-échantillonnage (÷2 fréquence)                         │
  │  5  → Réduction quantification (16→8 bits)                        │
  │  ── Étape 3 : Traitement signal ────────────────────────────────  │
  │  6  → Dé-saturation (soft-clipping tanh)                          │
  │  7  → Normalisation                                                │
  │  ── Étape 4 : Spatialisation ───────────────────────────────────  │
  │  8  → Extraire canal gauche (stéréo → mono)                       │
  │  9  → Stéréo 2.0 → 2.1 (ajout LFE)                               │
  │  10 → Stéréo 2.0 → 5.1 (up-mix surround)                         │
  │  ── Étape 6 : Synthèse ─────────────────────────────────────────  │
  │  11 → Générer onde sinusoïdale 440 Hz (mono)                      │
  │  12 → Générer sinus 440 Hz 5.1 (son tournant)                     │
  │  ── Général ────────────────────────────────────────────────────  │
  │  0  → Quitter                                                      │
  └───────────────────────────────────────────────────────────────────┘
""")

def ask(prompt: str) -> str:
    return input(f"  > {prompt} : ").strip()

def default_output(suffix: str) -> str:
    return f"output_{suffix}.wav"


def run():
    banner()
    wav = WAVFile()
    loaded = False

    while True:
        menu()
        choix = ask("Votre choix")

        # ── 1 : Charger ──────────────────────────────────────────────
        if choix == '1':
            path = ask("Chemin du fichier WAV")
            if not os.path.isfile(path):
                print(f"  ❌ Fichier introuvable : {path}")
                continue
            try:
                wav.load(path)
                loaded = True
                print(f"\n  ✅ Fichier chargé : {path}")
                wav.print_header()
            except Exception as e:
                print(f"  ❌ Erreur : {e}")

        # ── 2 : En-tête ──────────────────────────────────────────────
        elif choix == '2':
            if not loaded:
                print("  ⚠ Chargez d'abord un fichier (option 1).")
            else:
                wav.print_header()

        # ── 3 : Octets bruts ─────────────────────────────────────────
        elif choix == '3':
            if not loaded:
                print("  ⚠ Chargez d'abord un fichier (option 1).")
            else:
                print("\n  Premiers 44 octets (en-tête) en hexadécimal :")
                hex_str = ' '.join(f'{b:02X}' for b in wav.raw[:44])
                # Affichage sur lignes de 16
                for i in range(0, len(hex_str.split()), 16):
                    line = hex_str.split()[i:i+16]
                    ascii_part = ''.join(
                        chr(wav.raw[i+j]) if 32 <= wav.raw[i+j] < 127 else '.'
                        for j in range(len(line))
                    )
                    print(f"  {i:04X}  {' '.join(line):<48}  |{ascii_part}|")

        # ── 4 : Sous-échantillonnage ──────────────────────────────────
        elif choix == '4':
            if not loaded:
                print("  ⚠ Chargez d'abord un fichier."); continue
            m = ask("Méthode [moyenne/max]") or 'moyenne'
            out = ask(f"Fichier de sortie [{default_output('souséch')}]") or default_output('souséch')
            print()
            new_s, new_sr = sous_echantillonnage(wav, m)
            wav.save(out, new_s, new_sr, wav.num_channels, wav.bits_per_sample)

        # ── 5 : Réduction quantification ─────────────────────────────
        elif choix == '5':
            if not loaded:
                print("  ⚠ Chargez d'abord un fichier."); continue
            nb_str = ask("Nouveau nombre de bits [8]") or '8'
            new_bits = int(nb_str)
            out = ask(f"Fichier de sortie [{default_output(f'{new_bits}bits')}]") \
                  or default_output(f'{new_bits}bits')
            print()
            new_s = reduction_quantification(wav, new_bits)
            wav.save(out, new_s, wav.sample_rate, wav.num_channels, new_bits)

        # ── 6 : Dé-saturation ────────────────────────────────────────
        elif choix == '6':
            if not loaded:
                print("  ⚠ Chargez d'abord un fichier."); continue
            s_str = ask("Seuil de saturation (ratio 0-1) [0.95]") or '0.95'
            seuil = float(s_str)
            out = ask(f"Fichier de sortie [{default_output('desat')}]") or default_output('desat')
            print()
            new_s = desaturation(wav, seuil)
            wav.save(out, new_s, wav.sample_rate, wav.num_channels, wav.bits_per_sample)

        # ── 7 : Normalisation ─────────────────────────────────────────
        elif choix == '7':
            if not loaded:
                print("  ⚠ Chargez d'abord un fichier."); continue
            t_str = ask("Niveau cible (ratio 0-1) [0.95]") or '0.95'
            target = float(t_str)
            out = ask(f"Fichier de sortie [{default_output('norm')}]") or default_output('norm')
            print()
            new_s = normalisation(wav, target)
            wav.save(out, new_s, wav.sample_rate, wav.num_channels, wav.bits_per_sample)

        # ── 8 : Extraire canal gauche ─────────────────────────────────
        elif choix == '8':
            if not loaded:
                print("  ⚠ Chargez d'abord un fichier."); continue
            try:
                out = ask(f"Fichier de sortie [{default_output('mono_L')}]") or default_output('mono_L')
                print()
                new_s = extraire_canal_gauche(wav)
                wav.save(out, new_s, wav.sample_rate, 1, wav.bits_per_sample)
            except ValueError as e:
                print(f"  ❌ {e}")

        # ── 9 : 2.0 → 2.1 ────────────────────────────────────────────
        elif choix == '9':
            if not loaded:
                print("  ⚠ Chargez d'abord un fichier."); continue
            try:
                out = ask(f"Fichier de sortie [{default_output('21')}]") or default_output('21')
                print()
                new_s, new_ch = stereo_vers_21(wav)
                wav.save(out, new_s, wav.sample_rate, new_ch, wav.bits_per_sample)
            except ValueError as e:
                print(f"  ❌ {e}")

        # ── 10 : 2.0 → 5.1 ───────────────────────────────────────────
        elif choix == '10':
            if not loaded:
                print("  ⚠ Chargez d'abord un fichier."); continue
            try:
                att_str = ask("Atténuation canaux arrière (0-1) [0.5]") or '0.5'
                att = float(att_str)
                out = ask(f"Fichier de sortie [{default_output('51')}]") or default_output('51')
                print()
                new_s, new_ch = stereo_vers_51(wav, att)
                wav.save(out, new_s, wav.sample_rate, new_ch, wav.bits_per_sample)
                # Calcul byte rate affiché
                ba = new_ch * (wav.bits_per_sample // 8)
                br = wav.sample_rate * ba
                print(f"  ByteRate 5.1 : {wav.sample_rate} × {new_ch} × {wav.bits_per_sample//8} = {br} octets/s")
            except ValueError as e:
                print(f"  ❌ {e}")

        # ── 11 : Générer sinus 440 Hz mono ───────────────────────────
        elif choix == '11':
            sr_str  = ask("Fréquence d'échantillonnage [44100]") or '44100'
            dur_str = ask("Durée en secondes [1.0]") or '1.0'
            bps_str = ask("Bits par échantillon [16]") or '16'
            out = ask(f"Fichier de sortie [{default_output('sinus440')}]") or default_output('sinus440')
            print()
            sr  = int(sr_str)
            dur = float(dur_str)
            bps = int(bps_str)
            samples = generer_sinus_440(sr, dur, 0.8, bps)
            wav.save(out, samples, sr, 1, bps)

        # ── 12 : Sinus 440 Hz 5.1 ────────────────────────────────────
        elif choix == '12':
            sr_str  = ask("Fréquence d'échantillonnage [44100]") or '44100'
            dur_str = ask("Durée en secondes [3.0]") or '3.0'
            out = ask(f"Fichier de sortie [{default_output('sinus440_51')}]") or default_output('sinus440_51')
            print()
            sr  = int(sr_str)
            dur = float(dur_str)
            new_s, new_ch = generer_sinus_440_51(sr, dur, 16)
            wav.save(out, new_s, sr, new_ch, 16)
            br = sr * new_ch * 2
            print(f"  ByteRate 5.1 : {br} octets/s")

        # ── 0 : Quitter ───────────────────────────────────────────────
        elif choix == '0':
            print("\n  Au revoir !\n")
            break

        else:
            print("  ⚠ Option invalide.")

        input("\n  [Appuyez sur Entrée pour continuer]")


if __name__ == '__main__':
    run()
