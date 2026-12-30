# Agendamento de barbearia

Cliente escolhe serviço, barbeiro e horário livre sem trocar mensagem
no WhatsApp. Dono enxerga receita, serviço mais vendido, horário de
pico e falta. Python e SQLite, sem instalar biblioteca nenhuma.

Projeto de professor de Desenvolvimento de Sistemas, feito para aluno
copiar, entender e variar: salão, manicure, pet shop, oficina,
consultório pequeno.

## A regra que sustenta o sistema

Agendamento sem conflito. O mesmo barbeiro nunca fica com dois clientes
ao mesmo tempo, e a duração de cada serviço conta: corte de 40 minutos
bloqueia os horários seguintes, combo de 70 bloqueia mais. Almoço,
folga semanal e horário de funcionamento também são respeitados antes
de confirmar, não depois do cliente chegar.

## Três acessos

- **Cliente:** serviços, preços, duração e horários realmente livres do
  barbeiro escolhido.
- **Barbeiro:** a própria agenda do dia, cliente, serviço e horário.
- **Master, proprietário, com senha:** receita do dia, receita
  prevista, serviço mais vendido, horário de pico e cliente que falta.
  Senha guardada com hash e sal, nunca texto puro.

## Outras regras

- Preço guardado no agendamento. Reajuste amanhã não muda o corte de
  hoje.
- Cancelamento exige motivo, libera o horário e fica registrado.
- Falta fica registrada por cliente. Quem falta sem avisar aparece no
  relatório do dono, porque cadeira vazia é prejuízo direto.
- Horário livre é calculado, não chutado: funcionamento das 9h às 19h,
  almoço das 12h às 13h, passo de 10 minutos.

## Como rodar

Precisa de Python 3.10 ou mais novo. No Windows, o comando costuma ser
`python` em vez de `python3`.

```bash
python3 barbearia.py exemplo
python3 barbearia.py servicos
python3 barbearia.py relatorio --senha master123
python3 -m unittest discover -s testes
```

O exemplo cria dois barbeiros com folgas diferentes, quatro serviços,
atendimentos concluídos, um agendado, uma falta e um horário à tarde.
Senha master de demonstração: `master123`. Troque antes de usar de
verdade.

## Caminho de evolução, upgrade conforme o cliente pede

1. **Comissão e pacote:** comissão por barbeiro calculada do
   atendimento concluído, pacote mensal com saldo de cortes,
   fidelidade.
2. **Produto e estoque:** pomada, óleo e shampoo vendidos no balcão,
   com estoque e margem.
3. **Cliente conectado:** confirmação e lembrete por WhatsApp oficial,
   reagendamento pelo próprio cliente, avaliação depois do corte.
   Automação não oficial corre risco de bloquear o número da
   barbearia.
4. **RH:** escala pelo horário de pico, ponto, falta de funcionário,
   custo da folha comparado com faturamento. Folha oficial continua
   com o contador.

## Cuidados

Dado real de cliente e funcionário nunca vai para o GitHub. No
repositório entram código e exemplo fictício. Banco local precisa de
cópia de segurança diária.

## Para o aluno variar

Troque o contexto e pelo menos uma regra: manicure com serviço de 60
minutos, pet shop com banho por porte, oficina com box limitado,
professor particular com aula de 50 minutos e intervalo entre alunos.
Documente o que mudou e por quê.
