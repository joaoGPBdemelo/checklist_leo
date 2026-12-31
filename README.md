# Rekovery · Checklist de despesas

Site estático que todos os dias às 00:00 (UTC) lê o export financeiro da Rekovery,
compara cada saída com o orçamento/metas e publica:

- **Checklist do mês**: cada despesa prevista (aluguel, contabilidade, segurança social,
  pró-labore…) como ✅ paga, ⏳ por pagar ou 🔴 atrasada, conforme o dia de vencimento.
- **Gasto vs meta por grupo**: gasto real vs **teto fixo** (Corte) e vs **teto dinâmico**
  (Meta % × entradas do mês).
- **Saídas do mês**: todas as saídas com grupo/item atribuído; as não classificadas ficam
  a amarelo para rever.

O site só mostra **saídas** e o **total** de entradas.

> ⚠️ **Este repositório é público.** Nunca envies o export original do app para `data/`:
> ele tem nomes, telefones e emails de pacientes. Passa sempre primeiro pelo script de limpeza:
>
> ```bash
> python src/limpar_export.py ~/Downloads/export_XX-XX-XXXX_XX-XX-XXXX.xlsx
> ```
>
> Ele deixa só as colunas de que o site precisa (data, descrição, valor, tipo, status,
> categoria, método) e troca a descrição de todas as entradas por "Entrada". O ficheiro
> limpo vai para `data/`, e é esse que envias.

```
data/                  ← exports do app (.xlsx)
config/orcamento.yaml  ← grupos, tetos, metas e itens da checklist
src/build.py           ← lê, classifica, compara
src/template.html      ← layout do site
.github/workflows/checklist.yml  ← corre todo dia + publica no GitHub Pages
```

## Pôr online (uma vez)

1. Repositório: `joaoGPBdemelo/checklist_leo` (público, só com exports limpos).
2. **Settings → Pages → Build and deployment → Source: _GitHub Actions_.**
3. (Opcional) **Senha:** em `.github/workflows/checklist.yml` muda `USAR_SENHA: "false"` para `"true"` e cria o secret em **Settings → Secrets and variables → Actions**
   - Nome: `SITE_PASSWORD` · Valor: a senha do site.
   O URL do Pages é público, e é esta senha que protege a página (encriptada com StatiCrypt).
   Sem o secret, o workflow falha de propósito e não publica nada.
4. **Actions → Checklist diário → Run workflow** para correr a primeira vez.
   O link do site aparece no job `deploy`.

## Atualizar os dados

Exporta do app, corre `python src/limpar_export.py <export>` e envia o ficheiro limpo de
`data/`. Pelo site do GitHub é **Add file → Upload files** (escolhe a pasta `data`). Cada upload dispara o workflow na hora, e além disso ele
corre sozinho todo dia às 00:00 para atualizar os estados "por pagar" / "atrasado".

Podes deixar vários exports na pasta. O período de cada um vem do nome que a Vedius dá ao
ficheiro (`export_01-12-2026_31-12-2026.xlsx` = 1 a 31 de dezembro). Quando os períodos se
sobrepõem, **o ficheiro enviado mais recentemente manda no seu período**. Para corrigir um mês
antigo, basta exportar só esse mês e enviar.

## Mudar o orçamento

Tudo está em `config/orcamento.yaml`:

- `grupos`: teto fixo e meta % de cada grupo.
- `categorias_para_grupo`: categoria do app → grupo.
- `itens`: a checklist. Cada item tem nome, grupo, previsto, dia de vencimento e as regras
  para reconhecer o lançamento (`categorias` e/ou `descricao`, que é uma regex sem acentos).
  Usa `meses: [1, 7]` para itens semestrais ou `opcional: true` para itens que não
  devem aparecer como atrasados.

## Testar no computador

```bash
pip install -r requirements.txt
python src/build.py                    # hoje
python src/build.py --hoje 2026-11-15  # simula outra data
open site/index.html
```

## Notas

- Corre às 00:17 e às 06:23 UTC (Lisboa: igual no inverno, +1h no verão). Às 00:00 em ponto o GitHub atrasa ou salta agendamentos.
  À meia-noite o GitHub costuma atrasar os jobs alguns minutos.
- Status: **pago** (há lançamento no mês), **pago acima** (>10% acima do previsto),
  **por pagar** (ainda dentro do prazo), **atrasado** (passou o dia sem lançamento).

## Aba KPI (indicadores da clínica)

`kpi.html` (separador **KPI**) mostra, por mês: faturamento, atendimentos, pacientes pagantes,
pacientes novos, taxa de retorno, ticket médio, receita por atendimento, sessões vendidas,
resultado, e a divisão por profissional, tipo de atendimento, dia da semana, hora, serviço,
categoria e método de pagamento.

Usa duas fontes, ambas anónimas:

- **Exports financeiros** (`data/*.xlsx`): `limpar_export.py` troca o nome de cada paciente por um
  código anónimo (`P-3f9a1c2e`) e a descrição por um tipo de serviço sem nomes.
- **Fichas semanais de atendimentos** (`data/atendimentos/*.csv`). Para acrescentar um mês:

  ```bash
  python3 src/limpar_fichas.py ~/"repasse rk"/ficha_semanal_*.xlsx
  ```

  e envia os `.csv` criados em `data/atendimentos/` (nunca as fichas originais).

Os códigos dependem do ficheiro **`.salt`** desta pasta, que fica só no computador (não vai para o
GitHub). Não o apagues: sem ele os códigos mudam e a contagem de pacientes novos deixa de bater.

## Página do Léo (checklist manual)

`leo.html` (separador **Léo** no topo do site) serve para lançar à mão as saídas pessoais do Léo,
em três blocos, cada um com o seu formulário: **Saídas** (dia a dia), **Viagem, Educação e Saúde**
(à parte) e **Investimentos** (quadrante próprio). A página soma tudo e compara com a meta do mês
(teto fixo e Meta % × renda).

- As categorias, o bloco de cada uma e as metas estão em `config/leo.yaml` (a Saúde ainda não tem meta).
- **Os lançamentos são iguais em todos os aparelhos.** Ficam guardados no ficheiro `leo.json` do
  repositório **privado** `joaoGPBdemelo/checklist_leo_dados`, não neste repositório público.
- Sem rede, as alterações ficam guardadas no aparelho e são enviadas quando houver ligação.
- **Exportar cópia** e **Importar cópia** continuam disponíveis como cópia de segurança.

### Ligar a sincronização (uma vez)

1. Cria o repositório privado: github.com/new → nome `checklist_leo_dados` → **Private** →
   marca **Add a README file** → **Create repository**.
2. Cria um token: github.com/settings/personal-access-tokens/new
   - **Repository access → Only select repositories →** `checklist_leo_dados`
   - **Permissions → Repository permissions → Contents → Read and write**
   - **Generate token** e copia o valor (`github_pat_…`).
3. Em **cada aparelho** (telemóvel e computador), abre a página do Léo → **⚙ Sincronização** →
   cola o token → **Ligar**. O que esse aparelho já tinha lançado é juntado automaticamente.

O token fica guardado só no navegador desse aparelho e só dá acesso a esse repositório privado.
