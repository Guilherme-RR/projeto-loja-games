-- DROP DATABASE IF EXISTS gameshow;   -- tire o "--" só se quiser apagar tudo e recomeçar

CREATE DATABASE IF NOT EXISTS gameshow
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE gameshow;

-- Perfis vêm antes de usuários, pois usuarios.perfil_id aponta para esta tabela.
CREATE TABLE IF NOT EXISTS perfis (
    id_perfil     BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nome          VARCHAR(100) NOT NULL UNIQUE,
    descricao     VARCHAR(255),
    criado_em     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deletado_em   DATETIME NULL
);

CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario      BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nome            VARCHAR(255) NOT NULL,
    email           VARCHAR(255) NOT NULL UNIQUE,
    senha           VARCHAR(255) NOT NULL,
    celular         VARCHAR(20),
    data_nascimento DATE,
    cpf             VARCHAR(14) UNIQUE,
    perfil_id       BIGINT UNSIGNED NOT NULL,
    cep             VARCHAR(9),
    endereco        VARCHAR(255),
    numero          VARCHAR(20),
    complemento     VARCHAR(100),
    cidade          VARCHAR(100),
    estado          CHAR(2),
    criado_em       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em   TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deletado_em     DATETIME NULL,
    CONSTRAINT fk_usuarios_perfis
        FOREIGN KEY (perfil_id) REFERENCES perfis (id_perfil)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);

-- Plataforma é uma entidade própria do tema Loja Games.
CREATE TABLE IF NOT EXISTS plataformas (
    id_plataforma   BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nome            VARCHAR(100) NOT NULL UNIQUE,
    fabricante      VARCHAR(100) NOT NULL,
    tipo            VARCHAR(50) NOT NULL,
    data_lancamento DATE,
    criado_em       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em   TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Jogos ocupam o papel do recurso "produtos" do exemplo do professor.
CREATE TABLE IF NOT EXISTS jogos (
    id_jogo         BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nome            VARCHAR(255) NOT NULL,
    genero          VARCHAR(100) NOT NULL,
    plataforma_id   BIGINT UNSIGNED NOT NULL,
    preco           DECIMAL(10,2) NOT NULL,
    estoque         INT UNSIGNED NOT NULL DEFAULT 0,
    data_lancamento DATE,
    capa            VARCHAR(255),
    ativo           TINYINT(1) NOT NULL DEFAULT 1,
    criado_em       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em   TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_jogos_plataformas
        FOREIGN KEY (plataforma_id) REFERENCES plataformas (id_plataforma)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);
