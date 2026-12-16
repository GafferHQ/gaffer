//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2026, Lucien Fostier. All rights reserved.
//
//  Redistribution and use in source and binary forms, with or without
//  modification, are permitted provided that the following conditions are
//  met:
//
//     * Redistributions of source code must retain the above copyright
//       notice, this list of conditions and the following disclaimer.
//
//     * Redistributions in binary form must reproduce the above copyright
//       notice, this list of conditions and the following disclaimer in the
//       documentation and/or other materials provided with the distribution.
//
//     * Neither the name of Image Engine Design nor the names of any
//       other contributors to this software may be used to endorse or
//       promote products derived from this software without specific prior
//       written permission.
//
//  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
//  IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
//  THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
//  PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR
//  CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
//  EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
//  PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
//  PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
//  LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
//  NONINFRINGEMENT) OR OTHERWISE ARISING IN ANY WAY OUT OF THE USE OF THIS
//  SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
//
//////////////////////////////////////////////////////////////////////////

#pragma once

#include "GafferOFX/Export.h"

#include "Gaffer/Context.h"
#include "Gaffer/Node.h"
#include "Gaffer/ScriptNode.h"

#include "HostSupport/ofxhImageEffect.h"

#include <exception>
#include <map>
#include <unordered_set>
#include <vector>

namespace GafferOFX
{

class ClipInstance;
class OFXImageNode;

// Per-render state published on a `thread_local` stack for the duration
// of the plugin's render action. `getImage()` on clips consults the
// active entry to determine the render window, clip RoIs and output
// image.
struct GAFFEROFX_API RenderState
{
	OfxTime time;
	OfxRectI renderWindow;
	OfxPointD renderScale;
	double projectWidth = 0;
	double projectHeight = 0;
	Gaffer::ConstContextPtr context;
	std::map<std::string, OfxRectD> clipRoIs;
	OFX::Host::ImageEffect::Image *outputImage = nullptr;
	std::exception_ptr exception;
	std::map<std::string, OFX::Host::ImageEffect::Image*> prefetched;

	~RenderState()
	{
		if( outputImage )
		{
			outputImage->releaseReference();
		}
		for( auto &[name, img] : prefetched )
		{
			img->releaseReference();
		}
	}
};

// RAII guard that pushes a `RenderState` on the `thread_local` stack and
// pops it on destruction.
class GAFFEROFX_API RenderStateGuard
{
	public:
		RenderStateGuard( RenderState &renderState );
		~RenderStateGuard();
		const RenderState &renderState() const;
};

class GAFFEROFX_API EffectImageInstance : public OFX::Host::ImageEffect::Instance
{
	public :

		EffectImageInstance(
			OFX::Host::ImageEffect::ImageEffectPlugin* plugin,
			OFX::Host::ImageEffect::Descriptor& desc,
			const std::string& context
		);

		~EffectImageInstance() override;

		const std::string &getDefaultOutputFielding() const override;

		OFX::Host::ImageEffect::ClipInstance* newClipInstance(
			OFX::Host::ImageEffect::Instance* plugin,
			OFX::Host::ImageEffect::ClipDescriptor* descriptor,
			int index
			) override;

		OfxStatus vmessage(const char* type,
								const char* id,
								const char* format,
								va_list args) override;

		OfxStatus setPersistentMessage(const char* type,
											const char* id,
											const char* format,
											va_list args) override;

		OfxStatus clearPersistentMessage() override;
		OfxStatus mainEntry(const char *action, const void *handle, OFX::Host::Property::Set *inArgs, OFX::Host::Property::Set *outArgs) override;

		void getProjectSize(double& xSize, double& ySize) const override;
		void getProjectOffset(double& xOffset, double& yOffset) const override;
		void getProjectExtent(double& xSize, double& ySize) const override;
		double getProjectPixelAspectRatio() const override;
		double getEffectDuration() const override;
		double getFrameRate() const override;
		double getFrameRecursive() const override;
		void getRenderScaleRecursive(double &x, double &y) const override;


		OFX::Host::Param::Instance* newParam(const std::string& name, OFX::Host::Param::Descriptor& Descriptor) override;

		OfxStatus editBegin(const std::string& name) override;
		OfxStatus editEnd() override;

		void progressStart(const std::string &message, const std::string &messageid) override;
		void progressEnd() override;
		bool progressUpdate(double t) override;

		double timeLineGetTime() override;
		void timeLineGotoTime(double t) override;
		void timeLineGetBounds(double &t1, double &t2) override;

		void setNode(OFXImageNode* node);

		OFXImageNode* node();
		const OFXImageNode* node() const;
		const Gaffer::ScriptNode* scriptNode() const;

		/// Explicit teardown: dispatches `kOfxActionDestroyInstance` while
		/// param instances are still registered and the back-pointer is
		/// valid, then unregisters them. Must be called on the main thread
		/// outside computes.
		void shutdown();

		/// Pulls an RGBA-interleaved image from Gaffer for the given clip.
		/// Returns a new `Image` that owns its buffer; the caller must call
		/// `releaseReference()`.
		OFX::Host::ImageEffect::Image *fetchInputImage(
			const ClipInstance &clip, OfxTime time, const OfxRectI &region,
			const OfxRectD &regionOfDefinition
		) const;

		/// Returns the active render state on this thread, or nullptr if there
		/// is none.
		static RenderState *currentRenderState();

		/// Returns the instance dispatching on this thread, or nullptr outside
		/// `mainEntry`. Lets host-level suites, such as persistent messages,
		/// route to the originating node.
		static EffectImageInstance *currentInstance();

		/// The last persistent message set by the plugin on this instance.
		/// Empty when cleared or never set.
		void setPersistentMessage( const std::string &message );
		std::string persistentMessage() const;

		/// Returns true when a plugin may write to a parameter plug. Writes are
		/// refused during a Gaffer compute, where `setValue()` would cancel and
		/// wait on tasks that may be waiting for the compute itself. A warning
		/// is logged once per parameter.
		bool paramSetAllowed( const std::string &paramName ) const;

		private:

		OFXImageNode* m_node = nullptr;
		bool m_shutdown = false;
		mutable std::unordered_set<std::string> m_warnedSetValue;
		mutable std::mutex m_warnMutex;
		std::string m_persistentMessage;
		mutable std::mutex m_messageMutex;

};

} // namespace GafferOFX
