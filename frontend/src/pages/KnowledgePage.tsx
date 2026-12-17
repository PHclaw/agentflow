import React, { useState, useEffect, useCallback } from 'react'
import {
  Plus,
  Search,
  Upload,
  FileText,
  File,
  X,
  Download,
  Trash2,
  Eye,
  MoreVertical,
  BookOpen,
  Layers,
  Clock,
  CheckCircle,
  AlertCircle,
  Loader2,
  Grid,
  List,
  RefreshCw,
  Settings,
  FolderOpen,
} from 'lucide-react'
import { api, knowledge } from '../services/api'
import { downloadBlob } from '../lib/download'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Card } from '../components/ui/Card'
import { Modal, ConfirmModal } from '../components/ui/Modal'

interface KnowledgeBase {
  id: string
  name: string
  description: string
  document_count: number
  chunk_count: number
  created_at: string
  updated_at: string
  status: 'ready' | 'indexing' | 'empty' | 'error'
}

interface Document {
  id: number
  name: string
  type: string
  size: number
  chunks: number
  status: 'completed' | 'processing' | 'failed'
  created_at: string
}

export default function KnowledgePage() {
  const [knowledgeBases, setKnowledgeBases] = useState<KnowledgeBase[]>([])
  const [documents, setDocuments] = useState<Document[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedKB, setSelectedKB] = useState<KnowledgeBase | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [showUploadModal, setShowUploadModal] = useState(false)
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [showPreviewModal, setShowPreviewModal] = useState(false)
  const [previewDoc, setPreviewDoc] = useState<Document | null>(null)
  const [previewContent, setPreviewContent] = useState('')
  const [docToDelete, setDocToDelete] = useState<Document | null>(null)
  const [newKBName, setNewKBName] = useState('')
  const [newKBDescription, setNewKBDescription] = useState('')
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  /** 上传失败原因（后端返回的可读提示），空串表示没有失败 */
  const [uploadMessage, setUploadMessage] = useState('')
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid')
  /** 语义检索 */
  const [semanticQuery, setSemanticQuery] = useState('')
  const [searchResults, setSearchResults] = useState<any[]>([])
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [searchedOnce, setSearchedOnce] = useState(false)

  const handleSemanticSearch = async () => {
    if (!selectedKB || !semanticQuery.trim()) return
    setSearching(true)
    setSearchError('')
    try {
      const data = await knowledge.search(semanticQuery.trim(), [selectedKB.id], 5)
      setSearchResults(data?.results ?? [])
      setSearchedOnce(true)
    } catch (err: any) {
      setSearchResults([])
      setSearchError(err?.message || '检索失败')
    } finally {
      setSearching(false)
    }
  }

  useEffect(() => {
    loadKnowledgeBases()
  }, [])

  const loadKnowledgeBases = async () => {
    try {
      setLoading(true)
      const data = await api.get('/knowledge')
      setKnowledgeBases(Array.isArray(data?.knowledge_bases) ? data.knowledge_bases : [])
    } catch (error) {
      console.error('Failed to load knowledge bases:', error)
      setKnowledgeBases([])
    } finally {
      setLoading(false)
    }
  }

  const loadDocuments = async (kbId: string) => {
    try {
      const data = await api.get(`/knowledge/${kbId}/documents`)
      const raw = Array.isArray(data)
        ? data
        : Array.isArray(data?.documents)
          ? data.documents
          : []
      setDocuments(
        raw.map((d: Record<string, unknown>) => ({
          id: d.id as number,
          name: String(d.filename ?? d.name ?? ''),
          type: String(d.file_type ?? d.type ?? ''),
          size: Number(d.file_size ?? d.size ?? 0),
          chunks: Number(d.chunk_count ?? d.chunks ?? 0),
          status:
            d.status === 'failed'
              ? 'failed'
              : d.status === 'processing' || d.status === 'indexing'
                ? 'processing'
                : 'completed',
          created_at: String(d.created_at ?? ''),
        }))
      )
    } catch (error) {
      console.error('Failed to load documents:', error)
      setDocuments([])
    }
  }

  const handleCreateKB = async () => {
    if (!newKBName.trim()) return
    
    try {
      await api.post('/knowledge', {
        name: newKBName,
        description: newKBDescription,
      })
      setShowCreateModal(false)
      setNewKBName('')
      setNewKBDescription('')
      loadKnowledgeBases()
    } catch (error) {
      console.error('Failed to create KB:', error)
    }
  }

  const handleFileUpload = async (files: FileList) => {
    if (!selectedKB || files.length === 0) return

    setUploading(true)
    setUploadProgress(0)
    setUploadMessage('')

    const succeeded: string[] = []
    const failed: string[] = []

    try {
      for (let i = 0; i < files.length; i++) {
        const file = files[i]

        // 模拟上传进度
        for (let progress = 0; progress <= 100; progress += 10) {
          setUploadProgress(progress)
          await new Promise(resolve => setTimeout(resolve, 100))
        }

        try {
          await api.uploadFile(`/knowledge/${selectedKB.id}/documents`, file)
          succeeded.push(file.name)
        } catch (err: any) {
          // 逐个文件收集失败原因：整体try 会让第一个失败就把后面的文件全丢掉
          failed.push(`${file.name}：${err?.message || '上传失败'}`)
        }
      }

      loadDocuments(selectedKB.id)
      // 知识库列表里的文档数/分块数也要刷新：
      // 只刷文档列表会让顶部统计一直停在「0 个文档」
      loadKnowledgeBases()
      if (failed.length === 0) {
        setShowUploadModal(false)
      } else {
        // 此前失败只写console.error，界面上毫无提示，
        // 用户看到进度条走完就没了，完全不知道发生了什么
        setUploadMessage(
          `成功 ${succeeded.length} 个，失败 ${failed.length} 个：\n${failed.join('\n')}`
        )
      }
    } finally {
      setUploading(false)
      setUploadProgress(0)
    }
  }

  const handleSelectKB = (kb: KnowledgeBase) => {
    setSelectedKB(kb)
    loadDocuments(kb.id)
  }

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return bytes + ' B'
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
  }

  const getFileIcon = (type: string) => {
    switch (type.toLowerCase()) {
      case 'pdf':
        return <FileText className="w-5 h-5 text-red-500" />
      case 'docx':
      case 'doc':
        return <File className="w-5 h-5 text-blue-500" />
      case 'txt':
      case 'md':
        return <FileText className="w-5 h-5 text-slate-500" />
      default:
        return <File className="w-5 h-5 text-slate-400" />
    }
  }

  const handlePreviewDoc = async (doc: Document) => {
    setPreviewDoc(doc)
    setPreviewContent(`文件名: ${doc.name}\n类型: ${doc.type}\n大小: ${formatFileSize(doc.size)}\n分块数: ${doc.chunks}\n状态: ${doc.status}\n创建时间: ${doc.created_at}\n\n（文档内容预览功能开发中）`)
    setShowPreviewModal(true)
  }

  const handleDownloadDoc = async (doc: Document) => {
    if (!selectedKB) return
    try {
      const blob = await knowledge.downloadDocument(selectedKB.id, doc.id)
      await downloadBlob(blob, doc.name)
    } catch (error: any) {
      alert(error?.message || '下载失败')
    }
  }

  const handleDeleteDoc = (doc: Document) => {
    setDocToDelete(doc)
  }

  const confirmDeleteDoc = async () => {
    const doc = docToDelete
    setDocToDelete(null)
    if (!selectedKB || !doc) return

    try {
      await api.delete(`/knowledge/${selectedKB.id}/documents/${doc.id}`)
      loadDocuments(selectedKB.id)
      loadKnowledgeBases()
    } catch (error) {
      console.error('Delete failed:', error)
      alert('删除失败')
    }
  }

  return (
    <div className="p-6 lg:p-8 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            知识库管理
          </h1>
          <p className="mt-1 text-slate-500 dark:text-slate-400">
            上传和管理您的知识文档
          </p>
        </div>
        <Button leftIcon={<Plus className="w-4 h-4" />} onClick={() => setShowCreateModal(true)}>
          创建知识库
        </Button>
      </div>

      {/*
        手机上改成上下堆叠。

        原来是 `flex gap-6` + 左栏写死 `w-80`（320px）：在 375px 的手机上，
        左栏自己就 320px，加上 gap 和页面内边距直接超出屏幕 —— 右侧的文档区
        被挤成一条缝，而且整页产生横向滚动。改成 flex-col 后两栏各占满宽度，
        `lg:` 以上才恢复左右并排。
      */}
      <div className="flex flex-col lg:flex-row gap-6">
        {/* Left sidebar - Knowledge Bases */}
        <div className="w-full lg:w-80 lg:flex-shrink-0">
          <Card className="p-4">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-semibold text-slate-900 dark:text-white">
                知识库列表
              </h2>
              <button
                onClick={loadKnowledgeBases}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100"
              >
                <RefreshCw className="w-4 h-4" />
              </button>
            </div>

            <div className="relative mb-4">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
              <input
                type="text"
                placeholder="搜索知识库..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-sm"
              />
            </div>

            <div className="space-y-2">
              {knowledgeBases
                .filter(kb => kb.name.toLowerCase().includes(searchQuery.toLowerCase()))
                .map((kb) => (
                  <button
                    key={kb.id}
                    onClick={() => handleSelectKB(kb)}
                    className={`w-full p-3 rounded-xl text-left transition-colors ${
                      selectedKB?.id === kb.id
                        ? 'bg-brand-50 dark:bg-brand-900/30 border border-brand-200 dark:border-brand-800'
                        : 'hover:bg-slate-50 dark:hover:bg-slate-800'
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <div className={`p-2 rounded-lg ${
                        selectedKB?.id === kb.id
                          ? 'bg-brand-500'
                          : 'bg-slate-100 dark:bg-slate-700'
                      }`}>
                        <BookOpen className={`w-4 h-4 ${
                          selectedKB?.id === kb.id ? 'text-white' : 'text-slate-500'
                        }`} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-slate-900 dark:text-white truncate">
                          {kb.name}
                        </p>
                        <p className="text-xs text-slate-500 dark:text-slate-400">
                          {kb.document_count} 个文档
                        </p>
                      </div>
                      {kb.status === 'ready' ? (
                        <CheckCircle className="w-4 h-4 text-emerald-500" />
                      ) : kb.status === 'indexing' ? (
                        <Loader2 className="w-4 h-4 text-amber-500 animate-spin" />
                      ) : kb.status === 'empty' ? (
                        <FolderOpen className="w-4 h-4 text-slate-400" />
                      ) : (
                        <AlertCircle className="w-4 h-4 text-red-500" />
                      )}
                    </div>
                  </button>
                ))}
            </div>
          </Card>
        </div>

        {/* Main content - Documents */}
        <div className="flex-1">
          {selectedKB ? (
            <>
              {/* KB Header */}
              {/*
                知识库头部。

                原来这一行是 `flex items-start justify-between`，**没有 flex-wrap，
                左块也没有 min-w-0** —— 于是「设置 / 上传文档」两个按钮被挤出卡片
                甚至屏幕外。原因是 flex 子项默认 `min-width: auto`，左块的最小宽度
                就是它内容（标题 + 描述 + 三个统计项，统计项那行还是 `gap-6` 不换行）
                的宽度，压根压不下去；按钮组只能被顶出去。

                三处一起改才成立：
                - 外层改成手机竖排 / 桌面横排（`flex-col sm:flex-row`）
                - 左块加 `min-w-0`，允许它收缩到比内容窄，标题与描述 `break-words`
                - 统计行改成 `flex-wrap`，窄屏上分两行而不是撑宽整块
                按钮组在手机上各占一半宽度，点在拇指最容易够到的位置。
              */}
              <Card className="p-5 sm:p-6 mb-6">
                <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
                  <div className="min-w-0">
                    <h2 className="text-lg sm:text-xl font-semibold break-words text-slate-900 dark:text-white">
                      {selectedKB.name}
                    </h2>
                    <p className="mt-1 break-words text-slate-500 dark:text-slate-400">
                      {selectedKB.description}
                    </p>
                    <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 mt-4 text-sm">
                      <div className="flex items-center gap-2 text-slate-500">
                        <Layers className="w-4 h-4 shrink-0" />
                        {selectedKB.document_count} 个文档
                      </div>
                      <div className="flex items-center gap-2 text-slate-500">
                        <FileText className="w-4 h-4 shrink-0" />
                        {selectedKB.chunk_count} 个知识块
                      </div>
                      <div className="flex items-center gap-2 text-slate-500">
                        <Clock className="w-4 h-4 shrink-0" />
                        更新于 {new Date(selectedKB.updated_at).toLocaleDateString('zh-CN')}
                      </div>
                    </div>
                  </div>
                  <div className="flex gap-2 shrink-0">
                    <Button
                      variant="outline"
                      size="sm"
                      className="flex-1 sm:flex-none"
                      leftIcon={<Settings className="w-4 h-4" />}
                    >
                      设置
                    </Button>
                    <Button
                      size="sm"
                      className="flex-1 sm:flex-none"
                      leftIcon={<Upload className="w-4 h-4" />}
                      onClick={() => setShowUploadModal(true)}
                    >
                      上传文档
                    </Button>
                  </div>
                </div>
              </Card>

              {/* 语义检索：后端 /search 一直存在但前端从未调用过 */}
              <Card className="p-4">
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={semanticQuery}
                    onChange={(e) => setSemanticQuery(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') handleSemanticSearch()
                    }}
                    placeholder={`在「${selectedKB.name}」里检索内容…`}
                    className="flex-1 px-3.5 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:border-brand-400 transition-colors"
                  />
                  <Button
                    size="sm"
                    onClick={handleSemanticSearch}
                    disabled={searching || !semanticQuery.trim()}
                    leftIcon={searching ? undefined : <Search className="w-4 h-4" />}
                  >
                    {searching ? '检索中' : '检索'}
                  </Button>
                </div>

                {searchError && (
                  <p className="mt-3 px-3 py-2 rounded-lg bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900 text-xs text-red-600 dark:text-red-400">
                    {searchError}
                  </p>
                )}

                {searchResults.length > 0 && (
                  <div className="mt-3 space-y-2">
                    {searchResults.map((r, i) => (
                      <div
                        key={i}
                        className="px-3 py-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700"
                      >
                        <p className="text-sm text-slate-800 dark:text-slate-200 whitespace-pre-wrap break-words">
                          {r.content}
                        </p>
                        <p className="mt-1.5 text-xs text-slate-400 flex items-center gap-2">
                          <span className="truncate">{r.filename}</span>
                          <span>· 相关度 {(r.score * 100).toFixed(0)}%</span>
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                {searchResults.length === 0 && searchedOnce && !searchError && (
                  <p className="mt-3 text-xs text-slate-400">没有找到相关内容</p>
                )}
              </Card>

              {/* Documents */}
              {documents.length === 0 ? (
                <Card className="p-12 text-center">
                  <FolderOpen className="w-16 h-16 text-slate-300 mx-auto mb-4" />
                  <h3 className="text-lg font-medium text-slate-900 dark:text-white mb-2">
                    还没有文档
                  </h3>
                  <p className="text-slate-500 dark:text-slate-400 mb-6">
                    上传您的第一个文档开始构建知识库
                  </p>
                  <Button leftIcon={<Upload className="w-4 h-4" />} onClick={() => setShowUploadModal(true)}>
                    上传文档
                  </Button>
                </Card>
              ) : viewMode === 'grid' ? (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {documents.map((doc) => (
                    <Card key={doc.id} className="p-4 hover:shadow-lg transition-shadow">
                      <div className="flex items-start gap-3">
                        <div className="p-3 rounded-xl bg-slate-100 dark:bg-slate-800">
                          {getFileIcon(doc.type)}
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="font-medium text-slate-900 dark:text-white truncate">
                            {doc.name}
                          </p>
                          <p className="text-sm text-slate-500 mt-1">
                            {formatFileSize(doc.size)} · {doc.chunks} 块
                          </p>
                        </div>
                        <div className={`px-2 py-1 rounded-full text-xs font-medium ${
                          doc.status === 'completed'
                            ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400'
                            : doc.status === 'processing'
                            ? 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'
                            : 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
                        }`}>
                          {doc.status === 'completed' ? '就绪' : doc.status === 'processing' ? '处理中' : '失败'}
                        </div>
                      </div>
                      <div className="flex items-center gap-2 mt-4 pt-4 border-t border-slate-100 dark:border-slate-800">
                        <button
                          onClick={() => handlePreviewDoc(doc)}
                          className="flex-1 flex items-center justify-center gap-1 py-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 text-sm"
                        >
                          <Eye className="w-4 h-4" />
                          预览
                        </button>
                        <button
                          onClick={() => handleDownloadDoc(doc)}
                          className="flex-1 flex items-center justify-center gap-1 py-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 text-sm"
                        >
                          <Download className="w-4 h-4" />
                          下载
                        </button>
                        <button
                          onClick={() => handleDeleteDoc(doc)}
                          className="flex-1 flex items-center justify-center gap-1 py-1.5 rounded-lg text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20 text-sm"
                        >
                          <Trash2 className="w-4 h-4" />
                          删除
                        </button>
                      </div>
                    </Card>
                  ))}
                </div>
              ) : (
                <Card className="overflow-hidden">
                  {/* 同上：表格在手机上必然超宽，必须能横向滚而不是被 overflow-hidden
                      裁掉。默认视图是卡片，这里是用户手动切到列表时的退路。 */}
                  <div className="overflow-x-auto">
                    <table className="w-full">
                    <thead className="bg-slate-50 dark:bg-slate-800/50">
                      <tr>
                        <th className="px-6 py-4 text-left text-sm font-medium text-slate-500 dark:text-slate-400">
                          文档
                        </th>
                        <th className="px-6 py-4 text-left text-sm font-medium text-slate-500 dark:text-slate-400">
                          大小
                        </th>
                        <th className="px-6 py-4 text-left text-sm font-medium text-slate-500 dark:text-slate-400">
                          知识块
                        </th>
                        <th className="px-6 py-4 text-left text-sm font-medium text-slate-500 dark:text-slate-400">
                          状态
                        </th>
                        <th className="px-6 py-4 text-right text-sm font-medium text-slate-500 dark:text-slate-400">
                          操作
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-700">
                      {documents.map((doc) => (
                        <tr key={doc.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                          <td className="px-6 py-4">
                            <div className="flex items-center gap-3">
                              {getFileIcon(doc.type)}
                              <span className="font-medium text-slate-900 dark:text-white">
                                {doc.name}
                              </span>
                            </div>
                          </td>
                          <td className="px-6 py-4 text-slate-500 dark:text-slate-400">
                            {formatFileSize(doc.size)}
                          </td>
                          <td className="px-6 py-4 text-slate-500 dark:text-slate-400">
                            {doc.chunks}
                          </td>
                          <td className="px-6 py-4">
                            <span className={`px-2 py-1 rounded-full text-xs font-medium ${
                              doc.status === 'completed'
                                ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400'
                                : doc.status === 'processing'
                                ? 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'
                                : 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
                            }`}>
                              {doc.status === 'completed' ? '就绪' : doc.status === 'processing' ? '处理中' : '失败'}
                            </span>
                          </td>
                          <td className="px-6 py-4 text-right">
                            <div className="flex justify-end gap-1">
                              <button
                                onClick={() => handlePreviewDoc(doc)}
                                className="p-2 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100"
                                title="预览"
                              >
                                <Eye className="w-4 h-4" />
                              </button>
                              <button
                                onClick={() => handleDownloadDoc(doc)}
                                className="p-2 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100"
                                title="下载"
                              >
                                <Download className="w-4 h-4" />
                              </button>
                              <button
                                onClick={() => handleDeleteDoc(doc)}
                                className="p-2 rounded-lg text-red-500 hover:bg-red-50"
                                title="删除"
                              >
                                <Trash2 className="w-4 h-4" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  </div>
                </Card>
              )}
            </>
          ) : (
            <Card className="p-12 text-center">
              <BookOpen className="w-16 h-16 text-slate-300 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-slate-900 dark:text-white mb-2">
                选择一个知识库
              </h3>
              <p className="text-slate-500 dark:text-slate-400">
                {/* 不写「左侧」：手机上两栏是上下堆叠的，说「左侧」会指错方向 */}
                从列表中选择一个知识库来查看和管理文档
              </p>
            </Card>
          )}
        </div>
      </div>

      {/* Create KB Modal */}
      <Modal
        isOpen={showCreateModal}
        onClose={() => setShowCreateModal(false)}
        title="创建知识库"
        description="创建一个新的知识库来存储和管理您的文档"
      >
        <div className="space-y-4">
          <Input
            label="知识库名称"
            placeholder="输入知识库名称"
            value={newKBName}
            onChange={(e) => setNewKBName(e.target.value)}
          />
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
              描述（可选）
            </label>
            <textarea
              value={newKBDescription}
              onChange={(e) => setNewKBDescription(e.target.value)}
              placeholder="描述这个知识库的用途"
              rows={3}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white"
            />
          </div>
          <div className="flex justify-end gap-3 pt-4">
            <Button variant="outline" onClick={() => setShowCreateModal(false)}>
              取消
            </Button>
            <Button onClick={handleCreateKB} disabled={!newKBName.trim()}>
              创建
            </Button>
          </div>
        </div>
      </Modal>

      {/* Upload Modal */}
      <Modal
        isOpen={showUploadModal}
        onClose={() => !uploading && setShowUploadModal(false)}
        title="上传文档"
        description="支持 PDF、Word、文本等格式"
        size="lg"
      >
        <div className="space-y-4">
          <div
            className={`border-2 border-dashed rounded-xl p-8 text-center transition-colors ${
              uploading
                ? 'border-slate-300 bg-slate-50'
                : 'border-slate-300 dark:border-slate-600 hover:border-brand-400 dark:hover:border-brand-600'
            }`}
          >
            <input
              type="file"
              multiple
              accept=".pdf,.doc,.docx,.txt,.md,.csv"
              onChange={(e) => e.target.files && handleFileUpload(e.target.files)}
              disabled={uploading}
              className="hidden"
              id="file-upload"
            />
            <label htmlFor="file-upload" className="cursor-pointer">
              {uploading ? (
                <>
                  <Loader2 className="w-12 h-12 text-brand-500 mx-auto mb-4 animate-spin" />
                  <p className="text-slate-600 dark:text-slate-400">
                    上传中... {uploadProgress}%
                  </p>
                  <div className="w-full bg-slate-200 rounded-full h-2 mt-4 max-w-xs mx-auto">
                    <div
                      className="bg-brand-500 h-2 rounded-full transition-all"
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                </>
              ) : (
                <>
                  <Upload className="w-12 h-12 text-slate-400 mx-auto mb-4" />
                  <p className="text-slate-600 dark:text-slate-400 mb-2">
                    拖拽文件到此处，或<span className="text-brand-600">点击上传</span>
                  </p>
                  <p className="text-sm text-slate-400">
                    支持 PDF, DOC, DOCX, TXT, MD, CSV（最大 50MB）
                  </p>
                </>
              )}
            </label>
          </div>

          {/* 上传失败原因：必须让用户看到，否则只会觉得「点了没反应」 */}
          {uploadMessage && (
            <div className="px-4 py-3 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900">
              <p className="text-sm font-medium text-red-600 dark:text-red-400 mb-1">部分文件未上传</p>
              <p className="text-xs text-red-600/80 dark:text-red-400/80 whitespace-pre-wrap break-words">
                {uploadMessage}
              </p>
            </div>
          )}

          <div className="text-sm text-slate-500 dark:text-slate-400">
            <p className="font-medium mb-2">上传提示：</p>
            <ul className="list-disc list-inside space-y-1">
              <li>文档将自动进行分块和向量化处理</li>
              <li>建议单个文档不超过 50MB</li>
              <li>PDF 和 Word 文档将自动提取文本内容</li>
            </ul>
          </div>
        </div>
      </Modal>

      {/* Preview Modal */}
      <Modal
        isOpen={showPreviewModal}
        onClose={() => setShowPreviewModal(false)}
        title={previewDoc?.name || '文档预览'}
        size="lg"
      >
        <pre className="whitespace-pre-wrap text-sm text-slate-700 dark:text-slate-300 bg-slate-50 dark:bg-slate-800 p-4 rounded-lg max-h-96 overflow-y-auto">
          {previewContent}
        </pre>
      </Modal>

      <ConfirmModal
        isOpen={docToDelete !== null}
        onClose={() => setDocToDelete(null)}
        onConfirm={() => void confirmDeleteDoc()}
        title="删除文档"
        message={`确定要删除 "${docToDelete?.name ?? ''}" 吗？文档分块和向量索引会一并删除，无法恢复。`}
        confirmText="删除"
        variant="danger"
      />
    </div>
  )
}
