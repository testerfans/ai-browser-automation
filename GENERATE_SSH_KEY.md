# 生成SSH Key并添加到GitHub

## 步骤1：生成SSH Key

在PowerShell中执行以下命令生成SSH Key：

```powershell
ssh-keygen -t ed25519 -C "your_email@example.com"
```

**注意**：请将 `your_email@example.com` 替换为您在GitHub上使用的邮箱地址。

## 步骤2：按照提示操作

1. 当提示 "Enter file in which to save the key" 时，按 Enter 键使用默认路径
2. 当提示 "Enter passphrase" 时，可以设置一个密码（可选，但建议设置）
3. 当提示 "Enter same passphrase again" 时，再次输入密码（如果设置了的话）

## 步骤3：启动SSH代理

```powershell
Start-Service ssh-agent
Set-Service ssh-agent -StartupType Automatic
ssh-add $env:USERPROFILE\.ssh\id_ed25519
```

## 步骤4：复制公钥内容

```powershell
get-content $env:USERPROFILE\.ssh\id_ed25519.pub
```

复制输出的公钥内容，包括 `ssh-ed25519` 开头的部分。

## 步骤5：将公钥添加到GitHub

1. 登录GitHub
2. 点击右上角的头像，选择 "Settings"
3. 在左侧边栏选择 "SSH and GPG keys"
4. 点击 "New SSH key"
5. 在 "Title" 字段中输入一个描述性名称（例如："My Laptop"）
6. 在 "Key" 字段中粘贴您复制的公钥内容
7. 点击 "Add SSH key"

## 步骤6：验证连接

```powershell
ssh -T git@github.com
```

如果看到 "Hi username! You've successfully authenticated, but GitHub does not provide shell access."，则表示连接成功。

## 步骤7：推送代码到GitHub

现在您可以推送代码到GitHub仓库：

```powershell
git add .
git commit -m "Initial commit"
git push -u origin main
```

## 故障排除

如果遇到问题，请检查：

1. SSH代理是否正在运行
2. 公钥是否正确添加到GitHub
3. 邮箱地址是否与GitHub账户匹配
4. 仓库地址是否正确

## 参考链接

- [GitHub官方文档：生成新SSH密钥并添加到ssh-agent](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/generating-a-new-ssh-key-and-adding-it-to-the-ssh-agent)
- [GitHub官方文档：添加SSH密钥到GitHub账户](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/adding-a-new-ssh-key-to-your-github-account)
