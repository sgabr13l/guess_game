{{/* Labels comuns. Uso: include "guess-game.labels" (list . "backend") */}}
{{- define "guess-game.labels" -}}
{{- $root := index . 0 -}}
{{ include "guess-game.selector" . }}
app.kubernetes.io/version: {{ $root.Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ $root.Release.Service }}
helm.sh/chart: {{ $root.Chart.Name }}-{{ $root.Chart.Version }}
{{- end }}

{{/* Labels usadas nos seletores: não podem mudar depois da instalação. */}}
{{- define "guess-game.selector" -}}
{{- $root := index . 0 -}}
app.kubernetes.io/name: {{ $root.Chart.Name }}
app.kubernetes.io/instance: {{ $root.Release.Name }}
app.kubernetes.io/component: {{ index . 1 }}
{{- end }}
