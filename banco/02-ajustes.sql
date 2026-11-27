-- =====================================================================
-- 02-ajustes.sql
-- Executado automaticamente DEPOIS do banco-de-dados-eventos.sql original.
-- Alinha o banco ao Diagrama ER e às Regras de Negócio da apresentação:
--   1) Um ingresso (tipo de ingresso) pode estar em várias compras (0,n)
--   2) Uma compra pode levar mais de uma unidade do mesmo tipo (quantidade)
--   3) Trigger: ingressos vendidos <= capacidade do local
--   4) Trigger: idade do participante >= classificação indicativa
-- =====================================================================
USE gestao_eventos;
SET NAMES utf8mb4;

-- 1) Remove a restrição que permitia vender cada ingresso uma única vez
ALTER TABLE Tem DROP INDEX uq_tem_ingresso;

-- 2) Quantidade de unidades daquele ingresso dentro da compra
ALTER TABLE Tem
  ADD COLUMN quantidade INT NOT NULL DEFAULT 1,
  ADD CONSTRAINT ck_tem_quantidade CHECK (quantidade > 0);

DELIMITER $$

-- 3) Capacidade: soma o que já foi vendido (Pago + Pendente) para o evento
--    e bloqueia se a nova venda ultrapassar a capacidade máxima do local.
CREATE TRIGGER trg_tem_capacidade
BEFORE INSERT ON Tem
FOR EACH ROW
BEGIN
  DECLARE v_evento     INT;
  DECLARE v_capacidade INT;
  DECLARE v_vendidos   INT;

  SELECT i.fk_Evento_codigo, l.capacidade_maxima
    INTO v_evento, v_capacidade
    FROM Ingresso i
    JOIN Evento e  ON e.codigo = i.fk_Evento_codigo
    JOIN `Local` l ON l.codigo = e.fk_Local_codigo
   WHERE i.codigo = NEW.fk_Ingresso_codigo;

  SELECT COALESCE(SUM(t.quantidade), 0)
    INTO v_vendidos
    FROM Tem t
    JOIN Ingresso i         ON i.codigo = t.fk_Ingresso_codigo
    JOIN Compra_Pagamento c ON c.codigo = t.fk_Compra_Pagamento_codigo
   WHERE i.fk_Evento_codigo = v_evento
     AND c.status_compra IN ('Pago', 'Pendente');

  IF v_vendidos + NEW.quantidade > v_capacidade THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Capacidade do local esgotada para este evento.';
  END IF;
END$$

-- 4) Classificação indicativa: compara a idade do comprador na data do
--    evento com a idade mínima exigida ('Livre' = 0).
CREATE TRIGGER trg_tem_classificacao
BEFORE INSERT ON Tem
FOR EACH ROW
BEGIN
  DECLARE v_nasc          DATE;
  DECLARE v_data_evento   DATE;
  DECLARE v_classificacao VARCHAR(10);
  DECLARE v_idade_minima  INT;

  SELECT p.data_nasc INTO v_nasc
    FROM Compra_Pagamento c
    JOIN Participante p ON p.CPF = c.fk_Participante_CPF
   WHERE c.codigo = NEW.fk_Compra_Pagamento_codigo;

  SELECT DATE(e.horario_inicio), e.classificacao_indicativa
    INTO v_data_evento, v_classificacao
    FROM Ingresso i
    JOIN Evento e ON e.codigo = i.fk_Evento_codigo
   WHERE i.codigo = NEW.fk_Ingresso_codigo;

  SET v_idade_minima = IF(v_classificacao = 'Livre', 0,
                          CAST(SUBSTRING_INDEX(v_classificacao, ' ', 1) AS UNSIGNED));

  IF TIMESTAMPDIFF(YEAR, v_nasc, v_data_evento) < v_idade_minima THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Participante abaixo da classificação indicativa do evento.';
  END IF;
END$$

DELIMITER ;
