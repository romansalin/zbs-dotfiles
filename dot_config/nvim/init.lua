vim.g.mapleader = " "
vim.g.maplocalleader = "\\"

local path = vim.fn.stdpath("data") .. "/lazy/lazy.nvim"
local lockfile = vim.fn.stdpath("config") .. "/lazy-lock.json"
-- Review changes to the bootstrap separately from routine plugin updates.
local pinned = "85c7ff3711b730b4030d03144f6db6375044ae82"

-- A Git editor can inherit another repository's temporary index.
local env = vim.fn.environ()
for _, name in ipairs({
  "GIT_DIR",
  "GIT_WORK_TREE",
  "GIT_COMMON_DIR",
  "GIT_INDEX_FILE",
  "GIT_OBJECT_DIRECTORY",
  "GIT_ALTERNATE_OBJECT_DIRECTORIES",
  "GIT_IMPLICIT_WORK_TREE",
  "GIT_GRAFT_FILE",
  "GIT_REPLACE_REF_BASE",
  "GIT_PREFIX",
  "GIT_SHALLOW_FILE",
  "GIT_NAMESPACE",
  "GIT_CONFIG",
  "GIT_QUARANTINE_PATH",
}) do
  env[name] = nil
end
for name in pairs(env) do
  if name:match("^GIT_CONFIG_") and name ~= "GIT_CONFIG_NOSYSTEM" then
    env[name] = nil
  end
end

local function git(dir, ...)
  local cmd = {
    "git",
    "--no-optional-locks",
    "--no-replace-objects",
    "-C",
    dir,
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "core.fsmonitor=false",
    ...,
  }
  local result = vim.system(cmd, { text = true, env = env, clear_env = true }):wait(90000)
  if result.code ~= 0 then
    error("Git failed: " .. (result.stderr or ""))
  end
  return vim.trim(result.stdout)
end

local function verify(dir, commit)
  if
    vim.uv.fs_lstat(dir).type ~= "directory"
    or git(dir, "rev-parse", "--show-toplevel") ~= vim.uv.fs_realpath(dir)
    or git(dir, "rev-parse", "HEAD") ~= commit
    or git(dir, "status", "--porcelain", "--untracked-files=all", "--ignored", "--", ".", ":(exclude)doc/tags") ~= ""
  then
    error("Unexpected lazy.nvim checkout. Inspect " .. dir .. " and " .. lockfile .. " before restarting.")
  end
end

local function bootstrap()
  local lock = vim.json.decode(table.concat(vim.fn.readfile(lockfile), "\n"))
  local commit = (lock["lazy.nvim"] or {}).commit
  if commit ~= pinned then
    error("The lazy.nvim pin does not match " .. lockfile)
  end
  if vim.uv.fs_lstat(path) then
    verify(path, commit)
    return
  end

  vim.fn.mkdir(vim.fs.dirname(path), "p")
  local tmp = assert(vim.uv.fs_mkdtemp(path .. ".tmp.XXXXXX"))
  local ok, err = pcall(function()
    git(tmp, "init", "--quiet")
    git(tmp, "remote", "add", "origin", "https://github.com/folke/lazy.nvim.git")
    git(tmp, "fetch", "--depth=1", "--no-tags", "origin", commit)
    git(tmp, "checkout", "--detach", commit)
    verify(tmp, commit)
    assert(vim.uv.fs_rename(tmp, path))
  end)
  if not ok then
    vim.fn.delete(tmp, "rf")
    error(err)
  end
end

-- helm_ls accepts Helm filetypes. Leave unrelated YAML and templates alone.
local function helm_filetypes()
  local function template(path)
    local root = vim.fs.root(path, "Chart.yaml")
    if root and vim.startswith(path, root .. "/templates/") then
      return "helm"
    end
  end
  vim.filetype.add({
    pattern = {
      [".*/templates/.*%.ya?ml"] = template,
      [".*/templates/.*%.tpl"] = template,
      [".*/values%.ya?ml"] = function(path)
        if vim.fn.filereadable(vim.fs.dirname(path) .. "/Chart.yaml") == 1 then
          return "yaml.helm-values"
        end
      end,
    },
  })
end

-- Extend the existing LazyVim servers only when the project supplies the tools.
local function language_servers()
  local profile = vim.env.HOME .. "/.config/zbs/components"
  local stat = vim.uv.fs_lstat(profile)
  if not stat or stat.type ~= "file" then
    return {}
  end
  local groups = vim.split(vim.fn.readfile(profile, "", 1)[1] or "", ",")
  local servers = {}
  if not vim.tbl_contains(groups, "nvim") then
    return servers
  end
  if vim.tbl_contains(groups, "ruby") and vim.fn.executable("ruby-lsp") == 1 then
    servers.ruby_lsp = { mason = false }
  end
  if vim.tbl_contains(groups, "ios") and vim.fn.executable("sourcekit-lsp") == 1 then
    servers.sourcekit = { mason = false, filetypes = { "swift" } }
  end
  if vim.tbl_contains(groups, "flutter") and vim.fn.executable("flutter") == 1 and vim.fn.executable("dart") == 1 then
    servers.dartls = { mason = false }
  end
  for _, entry in ipairs({
    { "dotnet", "omnisharp", "omnisharp" },
    { "dotnet", "OmniSharp", "omnisharp" },
    { "php", "intelephense", "intelephense" },
    { "devops", "terraform-ls", "terraformls" },
    { "devops", "helm_ls", "helm_ls" },
    { "elixir", "elixir-ls", "elixirls" },
    { "zig", "zls", "zls" },
  }) do
    local group, command, server = unpack(entry)
    if vim.tbl_contains(groups, group) then
      local mason = vim.fn.stdpath("data") .. "/mason/bin/" .. command
      -- Mason adds its bin directory after this plugin specification loads.
      local launcher = vim.fn.exepath(command)
      if launcher ~= "" or vim.fn.executable(mason) == 1 then
        servers[server] = { mason = false }
        if server == "zls" or server == "elixirls" then
          servers[server].cmd = { launcher ~= "" and launcher or mason }
        elseif server == "helm_ls" then
          helm_filetypes()
        end
      end
    end
  end
  -- LazyVim enables Lua support for its own configuration in every profile.
  if vim.fn.exepath("lua-language-server") ~= "" then
    servers.lua_ls = { mason = false }
  end
  return servers
end

local function setup()
  bootstrap()
  vim.opt.rtp:prepend(path)
  -- The pinned manager prunes undiscovered dependencies on each install pass.
  -- Keep the original lock during startup and the installer's headless restore.
  local lazy = require("lazy")
  local lock = require("lazy.manage.lock")
  local update = lock.update
  lock.update = function() end
  local configured, failure = pcall(lazy.setup, {
    lockfile = lockfile,
    spec = {
      { "folke/lazy.nvim", branch = "main", commit = pinned, pin = true },
      { "LazyVim/LazyVim", import = "lazyvim.plugins" },
      { "neovim/nvim-lspconfig", optional = true, opts = { servers = language_servers() } },
      {
        "mason-org/mason.nvim",
        optional = true,
        opts = function(_, opts)
          if vim.fn.exepath("stylua") ~= "" then
            opts.ensure_installed = vim.tbl_filter(function(tool)
              return tool ~= "stylua"
            end, opts.ensure_installed or {})
          end
        end,
      },
      { import = "plugins" },
    },
    install = { colorscheme = { "catppuccin", "habamax" } },
  })
  if vim.env.ZBS_NVIM_INSTALL ~= "1" then
    lock.update = update
  end
  if not configured then
    error(failure)
  end
end

local ok, err = pcall(setup)
if not ok then
  vim.api.nvim_err_writeln("zbs: " .. tostring(err))
  if #vim.api.nvim_list_uis() == 0 then
    vim.cmd("cquit 1")
  end
end
