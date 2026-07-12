$env:PATH = "d:\Node\node-v24.18.0-win-x64;" + $env:PATH

# 测试前端代理是否正确转发到后端
$r1 = Invoke-WebRequest -Uri http://localhost:5173/api/health -UseBasicParsing
Write-Host "前端代理 /api/health: $($r1.StatusCode)"
Write-Host "Response: $($r1.Content)"

# 测试 WebSocket 代理
Write-Host "`n测试 WebSocket 代理..."
try {
    $ws = New-Object System.Net.WebSockets.ClientWebSocket
    $uri = New-Object System.Uri("ws://localhost:5173/api/chat")
    $ct = New-Object System.Threading.CancellationToken
    $connectTask = $ws.ConnectAsync($uri, $ct)
    $connectTask.Wait(5000)
    
    if ($ws.State -eq [System.Net.WebSockets.WebSocketState]::Open) {
        Write-Host "WebSocket 连接成功"
        
        # 发送消息
        $msg = [System.Text.Encoding]::UTF8.GetBytes('{"message":"你好"}')
        $buffer = New-Object System.ArraySegment[byte]($msg)
        $sendTask = $ws.SendAsync($buffer, [System.Net.WebSockets.WebSocketMessageType]::Text, $true, $ct)
        $sendTask.Wait(5000)
        Write-Host "消息发送成功"
        
        # 接收响应
        $recvBuffer = New-Object byte[] 4096
        $recvSegment = New-Object System.ArraySegment[byte]($recvBuffer)
        $recvTask = $ws.ReceiveAsync($recvSegment, $ct)
        $recvTask.Wait(10000)
        
        if ($recvTask.Result.MessageType -eq [System.Net.WebSockets.WebSocketMessageType]::Text) {
            $response = [System.Text.Encoding]::UTF8.GetString($recvBuffer, 0, $recvTask.Result.Count)
            Write-Host "收到响应: $response"
        }
        
        $ws.CloseAsync([System.Net.WebSockets.WebSocketCloseStatus]::NormalClosure, "", $ct).Wait()
    } else {
        Write-Host "WebSocket 连接失败: $($ws.State)"
    }
} catch {
    Write-Host "WebSocket 错误: $_"
}